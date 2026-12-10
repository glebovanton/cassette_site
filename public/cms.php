<?php
declare(strict_types=1);

// One fixed public query, one private cache, one refresh attempt per five minutes.
const CMS_TTL = 300;
const CMS_MAX_BYTES = 2 * 1024 * 1024;
const CMS_COLLECTIONS = ['allServices', 'allStudents', 'allTeachers', 'allFeedbacks', 'allPrices'];

function cmsValidData(mixed $data): bool {
    if (!is_object($data)) return false;
    foreach (CMS_COLLECTIONS as $key) {
        if (!isset($data->$key) || !is_array($data->$key)) return false;
        foreach ($data->$key as $record) {
            if (!is_object($record)) return false;
        }
    }
    return true;
}

function cmsReadJson(string $path): mixed {
    $raw = @file_get_contents($path, false, null, 0, CMS_MAX_BYTES + 1);
    if ($raw === false || strlen($raw) > CMS_MAX_BYTES) return null;
    return json_decode($raw);
}

function cmsReadConfig(string $directory, ?string $queryPath = null): object {
    $path = $directory . '/cassette-cms-config.json';
    if (is_link($path)) throw new RuntimeException('Invalid CMS configuration');
    $config = cmsReadJson($path);
    if (!is_object($config)
        || !is_string($config->token ?? null) || !preg_match('/\A[\x21-\x7e]{1,2048}\z/', $config->token)) {
        throw new RuntimeException('Invalid CMS configuration');
    }

    // The query is public build data, so it can be updated by the static deploy
    // account without granting that account access to the private CMS token.
    // Fall back to the legacy private query for older deployments/rollback.
    $queryPath ??= __DIR__ . '/cms-query.json';
    if (is_link($queryPath)) throw new RuntimeException('Invalid CMS query');
    if (is_file($queryPath)) {
        $queryData = cmsReadJson($queryPath);
        $query = is_object($queryData) ? ($queryData->query ?? null) : null;
    } else {
        $query = $config->query ?? null;
    }
    if (!is_string($query) || trim($query) === '') {
        throw new RuntimeException('Invalid CMS query');
    }
    return (object) ['token' => $config->token, 'query' => $query];
}

function cmsReadCache(string $path, string $key): ?object {
    $entry = cmsReadJson($path);
    if (!is_object($entry) || ($entry->key ?? null) !== $key
        || !is_int($entry->fetchedAt ?? null) || !cmsValidData($entry->data ?? null)) return null;
    return $entry;
}

function cmsFresh(?object $entry, int $now): bool {
    return $entry !== null && $entry->fetchedAt <= $now && $now - $entry->fetchedAt < CMS_TTL;
}

function cmsWriteCache(string $path, object $entry): void {
    $raw = json_encode($entry, JSON_THROW_ON_ERROR | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    if (strlen($raw) > CMS_MAX_BYTES) throw new RuntimeException('CMS cache too large');
    $temp = tempnam(dirname($path), 'cassette-cms-temp-');
    if ($temp === false) throw new RuntimeException('CMS cache unavailable');
    try {
        if (dirname($temp) !== realpath(dirname($path)) || !chmod($temp, 0600)
            || file_put_contents($temp, $raw) !== strlen($raw) || !rename($temp, $path)) {
            throw new RuntimeException('CMS cache write failed');
        }
    } finally {
        if (is_file($temp)) @unlink($temp);
    }
}

function cmsFetch(object $config): object {
    if (!function_exists('curl_init')) throw new RuntimeException('CMS cURL unavailable');
    $curl = curl_init('https://graphql.datocms.com/');
    if ($curl === false) throw new RuntimeException('CMS transport unavailable');
    $body = '';
    try {
        if (!curl_setopt_array($curl, [
            CURLOPT_POST => true,
            CURLOPT_POSTFIELDS => json_encode(['query' => $config->query, 'variables' => ['limit' => 50]], JSON_THROW_ON_ERROR),
            CURLOPT_HTTPHEADER => ['Authorization: Bearer ' . $config->token, 'Content-Type: application/json', 'Accept: application/json'],
            CURLOPT_CONNECTTIMEOUT => 3,
            CURLOPT_TIMEOUT => 6,
            CURLOPT_FOLLOWLOCATION => false,
            CURLOPT_SSL_VERIFYPEER => true,
            CURLOPT_SSL_VERIFYHOST => 2,
            CURLOPT_WRITEFUNCTION => static function ($handle, string $chunk) use (&$body): int {
                if (strlen($body) + strlen($chunk) > CMS_MAX_BYTES) return 0;
                $body .= $chunk;
                return strlen($chunk);
            },
        ])) throw new RuntimeException('CMS transport configuration failed');
        if (curl_exec($curl) === false || curl_getinfo($curl, CURLINFO_RESPONSE_CODE) !== 200) {
            throw new RuntimeException('CMS request failed');
        }
        $result = json_decode($body, false, 512, JSON_THROW_ON_ERROR);
        if (!is_object($result) || !empty($result->errors) || !cmsValidData($result->data ?? null)) {
            throw new RuntimeException('CMS response invalid');
        }
        return $result->data;
    } finally {
        curl_close($curl);
    }
}

// Return only the known public data; never expose config, upstream errors or paths.
// A non-blocking lock lets concurrent requests use the last valid response.
function cmsGet(string $directory, ?callable $fetch = null, ?int $clock = null, ?string $queryPath = null): array {
    $config = cmsReadConfig($directory, $queryPath);
    $key = hash('sha256', $config->query . ':50');
    $path = $directory . '/cassette-cms-cache.json';
    $lockPath = $directory . '/cassette-cms-refresh.lock';
    $now = $clock ?? time();
    $entry = cmsReadCache($path, $key);
    if (cmsFresh($entry, $now)) return ['state' => 'hit', 'data' => $entry->data];
    $fallback = static fn (?object $cached): array => $cached === null
        ? ['state' => 'unavailable', 'data' => null]
        : ['state' => 'stale', 'data' => $cached->data];

    $oldUmask = umask(0077);
    try {
        $lock = @fopen($lockPath, 'c+b');
    } finally {
        umask($oldUmask);
    }
    if ($lock === false) return $fallback($entry);
    try {
        if (!flock($lock, LOCK_EX | LOCK_NB)) return $fallback($entry);
        // Re-read after the lock: another worker may have finished refreshing.
        $now = $clock ?? time();
        $entry = cmsReadCache($path, $key);
        if (cmsFresh($entry, $now)) return ['state' => 'hit', 'data' => $entry->data];
        rewind($lock);
        $raw = stream_get_contents($lock, 32);
        if ($raw === false || ($raw !== '' && !preg_match('/\A[0-9]{1,12}\z/', $raw))) return $fallback($entry);
        $lastAttempt = $raw === '' ? 0 : (int) $raw;
        // Back off after BOTH successful and failed calls. Persist before calling upstream.
        if ($lastAttempt > 0 && ($now < $lastAttempt || $now - $lastAttempt < CMS_TTL)) return $fallback($entry);
        $stamp = (string) $now;
        rewind($lock);
        if (!ftruncate($lock, 0) || fwrite($lock, $stamp) !== strlen($stamp) || !fflush($lock)) return $fallback($entry);
        try {
            $data = ($fetch ?? 'cmsFetch')($config);
            if (!cmsValidData($data)) throw new RuntimeException('Invalid CMS data');
            cmsWriteCache($path, (object) ['key' => $key, 'fetchedAt' => $clock ?? time(), 'data' => $data]);
            return ['state' => 'refresh', 'data' => $data];
        } catch (Throwable) {
            return $fallback($entry);
        }
    } finally {
        fclose($lock);
    }
}

function cmsRespond(): void {
    ini_set('display_errors', '0');
    header('Content-Type: application/json; charset=utf-8');
    header('X-Content-Type-Options: nosniff');
    header('Cache-Control: no-store');
    if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'GET') {
        header('Allow: GET');
        http_response_code(405);
        echo '{"error":"method_not_allowed"}';
        return;
    }
    // Never use visitor-supplied query, token, endpoint or cache key.
    if (($_SERVER['QUERY_STRING'] ?? '') !== '') {
        http_response_code(400);
        echo '{"error":"unexpected_query"}';
        return;
    }
    try {
        $result = cmsGet(dirname(__DIR__));
        header('X-CMS-Cache: ' . $result['state']);
        if ($result['data'] !== null) {
            header('Cache-Control: public, max-age=' . ($result['state'] === 'stale' ? '10' : '60'));
            echo json_encode($result['data'], JSON_THROW_ON_ERROR | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
            return;
        }
    } catch (Throwable) {
        // The build snapshot remains available in the frontend.
    }
    http_response_code(503);
    header('Cache-Control: no-store');
    header('Retry-After: 60');
    echo '{"error":"cms_unavailable"}';
}

if (realpath($_SERVER['SCRIPT_FILENAME'] ?? '') === __FILE__) cmsRespond();
