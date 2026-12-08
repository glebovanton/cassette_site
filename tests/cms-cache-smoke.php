<?php
declare(strict_types=1);
require __DIR__ . '/../public/cms.php';

function check(bool $condition, string $message): void {
    if (!$condition) throw new RuntimeException($message);
}
function fixture(string $id): object {
    $data = new stdClass();
    foreach (CMS_COLLECTIONS as $key) $data->$key = [(object) ['id' => $id]];
    return $data;
}
function verify(array $response, string $state, ?string $id): void {
    check($response['state'] === $state, 'Unexpected cache state: ' . $response['state']);
    check(($response['data']->allPrices[0]->id ?? null) === $id, 'Unexpected cache payload');
}

$dir = sys_get_temp_dir() . '/cassette-cms-test-' . bin2hex(random_bytes(8));
if (!mkdir($dir, 0700)) throw new RuntimeException('Cannot create test directory');
try {
    $config = $dir . '/cassette-cms-config.json';
    $lockPath = $dir . '/cassette-cms-refresh.lock';
    $cachePath = $dir . '/cassette-cms-cache.json';
    file_put_contents($config, json_encode(['token' => 'fake-token', 'query' => 'fixed-query']));
    chmod($config, 0600);
    $calls = 0;
    $live = static function (object $config) use (&$calls): object {
        check($config->token === 'fake-token' && $config->query === 'fixed-query', 'Configuration mismatch');
        $calls++;
        return fixture('v' . $calls);
    };
    $offline = static function () use (&$calls): object {
        $calls++;
        throw new RuntimeException('fake upstream failure');
    };
    verify(cmsGet($dir, $live, 1000), 'refresh', 'v1');
    for ($i = 0; $i < 100; $i++) verify(cmsGet($dir, $live, 1299), 'hit', 'v1');
    check($calls === 1, 'Fresh cache must not call upstream');
    check((fileperms($cachePath) & 0777) === 0600 && (fileperms($lockPath) & 0777) === 0600, 'Private files must be 0600');

    $held = fopen($lockPath, 'c+b');
    check(flock($held, LOCK_EX), 'Cannot simulate parallel refresh');
    verify(cmsGet($dir, $live, 1300), 'stale', 'v1');
    check($calls === 1, 'Parallel request must not call upstream');
    flock($held, LOCK_UN);
    fclose($held);

    verify(cmsGet($dir, $offline, 1300), 'stale', 'v1');
    verify(cmsGet($dir, $live, 1301), 'stale', 'v1');
    verify(cmsGet($dir, $live, 1599), 'stale', 'v1');
    check($calls === 2, 'Failed attempts must be throttled');
    verify(cmsGet($dir, $live, 1600), 'refresh', 'v3');
    $invalid = static function () use (&$calls): object { $calls++; return (object) ['allPrices' => []]; };
    verify(cmsGet($dir, $invalid, 1900), 'stale', 'v3');
    verify(cmsGet($dir, $live, 1901), 'stale', 'v3');
    check($calls === 4, 'Invalid data must be throttled and not cached');

    unlink($cachePath);
    verify(cmsGet($dir, $live, 1902), 'unavailable', null);
    verify(cmsGet($dir, $offline, 2200), 'unavailable', null);
    verify(cmsGet($dir, $live, 2201), 'unavailable', null);
    check($calls === 5, 'Cold failure must be throttled');
    verify(cmsGet($dir, $live, 2500), 'refresh', 'v6');

    // Corrupt throttle state must fail closed instead of creating unlimited upstream calls.
    file_put_contents($lockPath, 'corrupt');
    verify(cmsGet($dir, $live, 2800), 'stale', 'v6');
    check($calls === 6, 'Broken lock must not call upstream');
    echo "CMS CACHE SMOKE: OK (TTL, locking, failure backoff, private files, recovery)\n";
} finally {
    foreach (glob($dir . '/*') as $path) unlink($path);
    rmdir($dir);
}
