<?php

declare(strict_types=1);

umask(0077);

function fail(string $message): never
{
    fwrite(STDERR, $message . PHP_EOL);
    exit(1);
}

if (PHP_SAPI !== 'cli' || $argc !== 2) {
    fail('Usage: generate-mail-config.php OUTPUT_FILE');
}

$from = trim((string) getenv('MAIL_FROM'));

$to = array_values(array_unique(array_map(
    'trim',
    explode(',', (string) getenv('MAIL_TO'))
)));

if (!filter_var($from, FILTER_VALIDATE_EMAIL)) {
    fail('Invalid MAIL_FROM');
}

foreach ($to as $recipient) {
    if (!filter_var($recipient, FILTER_VALIDATE_EMAIL)) {
        fail('Invalid MAIL_TO');
    }
}

$config = [
    'from' => $from,
    'to' => $to,
    'origins' => [
        'https://cassette.by',
        'https://www.cassette.by',
    ],
];

$output = $argv[1];
$content = "<?php\n\nreturn " . var_export($config, true) . ";\n";
$temp = tempnam(dirname($output), '.mail-config-');

if ($temp === false) {
    fail('Cannot create temporary config');
}

if (
    !chmod($temp, 0600)
    || file_put_contents($temp, $content, LOCK_EX) !== strlen($content)
    || !rename($temp, $output)
) {
    @unlink($temp);
    fail('Cannot save mail config');
}

echo 'MAIL CONFIG: OK', PHP_EOL;
