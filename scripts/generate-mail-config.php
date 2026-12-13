<?php

declare(strict_types=1);

use function Cassette\Forms\{telegramConfig, validEmail};

umask(0077);

function fail(string $message): never
{
    fwrite(STDERR, $message . PHP_EOL);
    exit(1);
}

if (PHP_SAPI !== 'cli' || $argc !== 2) {
    fail('Usage: generate-mail-config.php OUTPUT_FILE');
}

require_once __DIR__ . '/../public/sendmail.php';

$from = trim((string) getenv('MAIL_FROM'));

$to = array_values(array_unique(array_map(
    'trim',
    explode(',', (string) getenv('MAIL_TO'))
)));

if (!validEmail($from)) {
    fail('Invalid MAIL_FROM');
}

foreach ($to as $recipient) {
    if (!validEmail($recipient)) {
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

// Only explicit opt-in adds Telegram credentials to the private config.
$enabled = getenv('TELEGRAM_ENABLED');
if (!in_array($enabled, [false, '', 'false', 'true'], true)) {
    fail('TELEGRAM_ENABLED must be true or false');
}
$config['TELEGRAM_ENABLED'] = $enabled === 'true';
if ($config['TELEGRAM_ENABLED']) {
    try {
        $telegram = telegramConfig([
            'TELEGRAM_BOT_TOKEN' => getenv('TELEGRAM_BOT_TOKEN'),
            'TELEGRAM_CHAT_ID' => getenv('TELEGRAM_CHAT_ID'),
        ]);
    } catch (RuntimeException $error) {
        fail('Missing or invalid Telegram configuration secrets');
    }
    $config['TELEGRAM_BOT_TOKEN'] = $telegram['bot_token'];
    $config['TELEGRAM_CHAT_ID'] = $telegram['chat_id'];
}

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
