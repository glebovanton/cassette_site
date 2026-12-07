<?php
declare(strict_types=1);

ini_set('display_errors', '0');

// The real configuration and rate-limit state must live OUTSIDE the web root.
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

function respond(int $status, string $code): void {
    http_response_code($status);
    echo json_encode(['ok' => $status === 200, 'code' => $code]);
    exit;
}

function validEmail($value): bool {
    return is_string($value)
        && strlen($value) <= 254
        && !preg_match('/[\r\n\x00]/', $value)
        && filter_var($value, FILTER_VALIDATE_EMAIL) !== false;
}

function textField(string $key, int $max, bool $required = true): ?string {
    if (!array_key_exists($key, $_POST)) return $required ? null : '';
    $raw = $_POST[$key];
    if (!is_string($raw)) return null;
    // Reject invalid UTF-8 and unsafe control characters; allow newlines only in message.
    if (!preg_match('//u', $raw) || preg_match('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/', $raw)) return null;
    if ($key !== 'message' && preg_match('/[\r\n\t]/', $raw)) return null;
    $value = trim($raw);
    if ($value === '') return $required ? null : '';
    return preg_match('/\A.{1,' . $max . '}\z/us', $value) === 1 ? $value : null;
}

// A bounded, private, per-IP and global fixed-window limiter with exclusive locking.
function rateLimit(string $file, string $ip): bool {
    $handle = @fopen($file, 'c+b');
    if ($handle === false) throw new RuntimeException('Limiter unavailable');
    try {
        @chmod($file, 0600);
        if (!flock($handle, LOCK_EX)) throw new RuntimeException('Limiter lock unavailable');
        $now = time();
        $window = 600;
        rewind($handle);
        $raw = stream_get_contents($handle, 262145);
        if ($raw === false || strlen($raw) > 262144) throw new RuntimeException('Limiter state invalid');
        $state = $raw === '' ? [] : json_decode($raw, true);
        if (!is_array($state)) throw new RuntimeException('Limiter state invalid');
        if (!isset($state['start']) || !is_int($state['start']) || $now < $state['start'] || $now - $state['start'] >= $window) {
            $state = ['start' => $now, 'total' => 0, 'ips' => []];
        }
        if (!is_array($state['ips'] ?? null) || !is_int($state['total'] ?? null)) throw new RuntimeException('Limiter state invalid');
        $key = hash('sha256', $ip);
        $count = $state['ips'][$key] ?? 0;
        if ($count >= 5 || $state['total'] >= 60) return false;
        $state['ips'][$key] = $count + 1;
        $state['total']++;
        $encoded = json_encode($state, JSON_THROW_ON_ERROR);
        rewind($handle);
        if (!ftruncate($handle, 0) || fwrite($handle, $encoded) !== strlen($encoded) || !fflush($handle)) {
            throw new RuntimeException('Limiter write failed');
        }
        return true;
    } finally {
        flock($handle, LOCK_UN);
        fclose($handle);
    }
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    header('Allow: POST');
    respond(405, 'method_not_allowed');
}
$type = strtolower(trim(explode(';', $_SERVER['CONTENT_TYPE'] ?? '')[0]));
if ($type !== 'application/x-www-form-urlencoded') respond(415, 'unsupported_media_type');
if ((int) ($_SERVER['CONTENT_LENGTH'] ?? 0) > 65536) respond(413, 'request_too_large');
if (($_SERVER['HTTP_SEC_FETCH_SITE'] ?? '') === 'cross-site') respond(403, 'origin_not_allowed');

$name = textField('name', 120, false);
// Accept the previous field name during rollout, but only for telephone numbers.
$phone = textField(array_key_exists('phone', $_POST) ? 'phone' : 'email', 64);
$message = textField('message', 3000, false);
if ($name === null || $phone === null || $message === null) respond(422, 'invalid_fields');

$digits = preg_replace('/\D/', '', $phone);
if (preg_match('/\A\+?[0-9(). -]+\z/', $phone) !== 1
    || strlen($digits) < 7 || strlen($digits) > 15) respond(422, 'invalid_fields');

try {
    // Assumes public/sendmail.php is deployed directly in the actual document root.
    $privateDir = dirname(__DIR__);
    $configPath = $privateDir . '/cassette-mail-config.php';
    if (!is_file($configPath) || !is_readable($configPath)) respond(503, 'mail_unavailable');
    $config = require $configPath;
    if (!is_array($config)) respond(503, 'mail_unavailable');
    $from = $config['from'] ?? null;
    $recipients = $config['to'] ?? null;
    $origins = $config['origins'] ?? null;
    if (!validEmail($from) || !is_array($recipients) || !$recipients || !is_array($origins) || !$origins) respond(503, 'mail_unavailable');
    foreach ($recipients as $recipient) {
        if (!validEmail($recipient)) respond(503, 'mail_unavailable');
    }
    $origin = $_SERVER['HTTP_ORIGIN'] ?? '';
    if ($origin !== '' && !in_array($origin, $origins, true)) respond(403, 'origin_not_allowed');

    $ip = $_SERVER['REMOTE_ADDR'] ?? '';
    if (!filter_var($ip, FILTER_VALIDATE_IP)) respond(503, 'mail_unavailable');
    if (!rateLimit($privateDir . '/cassette-mail-rate-limit.json', $ip)) {
        header('Retry-After: 600');
        respond(429, 'rate_limited');
    }

    // Only the configured sender and recipients are used in headers.
    // All user content is plain text in the message body.
    $headers = [
        'From' => $from,
        'MIME-Version' => '1.0',
        'Content-Type' => 'text/plain; charset=UTF-8',
        'Content-Transfer-Encoding' => '8bit',
    ];
    $subject = '=?UTF-8?B?' . base64_encode('Новая заявка с Cassette.by') . '?=';
    $body = "Phone: " . $phone;
    if ($name !== '') $body .= "\nName: " . $name;
    if ($message !== '') $body .= "\n\n" . $message;
    if (!@mail(implode(', ', $recipients), $subject, $body, $headers)) {
        respond(503, 'mail_unavailable');
    }
    respond(200, 'accepted');
} catch (Throwable $e) {
    // Never return exception messages, user input, paths, or configuration.
    respond(503, 'mail_unavailable');
}
