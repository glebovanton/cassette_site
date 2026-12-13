<?php
declare(strict_types=1);

// Test-only, injected into PHP's loopback server. Never deployed.
namespace Cassette\Forms;

// Allow the same tests on machines with or without the cURL extension.
foreach (['CURLOPT_POST', 'CURLOPT_POSTFIELDS', 'CURLOPT_HTTPHEADER', 'CURLOPT_RETURNTRANSFER',
    'CURLOPT_CONNECTTIMEOUT', 'CURLOPT_TIMEOUT', 'CURLOPT_FOLLOWLOCATION',
    'CURLOPT_SSL_VERIFYPEER', 'CURLOPT_SSL_VERIFYHOST', 'CURLINFO_HTTP_CODE'] as $index => $name) {
    if (!defined($name)) {
        define($name, 100000 + $index);
    }
}

function telegramTestMode(): string
{
    $path = getenv('TELEGRAM_TEST_MODE');
    return $path && is_file($path) ? trim(file_get_contents($path)) : 'ok';
}

function function_exists(string $name): bool
{
    return $name === 'curl_init' ? telegramTestMode() !== 'no-curl' : \function_exists($name);
}

function curl_init(string $url): object|false
{
    if ($url !== 'https://api.telegram.org/bot' . getenv('TELEGRAM_TEST_TOKEN') . '/sendMessage') {
        throw new \RuntimeException('Unexpected Telegram URL');
    }
    if (telegramTestMode() === 'init-failure') return false;
    return (object) ['options' => [], 'status' => 0];
}

function curl_setopt_array(object $handle, array $options): bool
{
    $expected = [CURLOPT_POST => true, CURLOPT_HTTPHEADER => ['Content-Type: application/json'],
        CURLOPT_RETURNTRANSFER => true, CURLOPT_FOLLOWLOCATION => false,
        CURLOPT_SSL_VERIFYPEER => true, CURLOPT_SSL_VERIFYHOST => 2];
    foreach ($expected as $key => $value) {
        if (($options[$key] ?? null) !== $value) {
            throw new \RuntimeException('Unsafe Telegram request option');
        }
    }
    if (($options[CURLOPT_CONNECTTIMEOUT] ?? 0) <= 0 || $options[CURLOPT_CONNECTTIMEOUT] > 3
        || ($options[CURLOPT_TIMEOUT] ?? 0) <= 0 || $options[CURLOPT_TIMEOUT] > 8) {
        throw new \RuntimeException('Unexpected timeout');
    }
    if (telegramTestMode() === 'options-failure') return false;
    $handle->options = $options;
    return true;
}

function curl_exec(object $handle)
{
    $payload = json_decode($handle->options[CURLOPT_POSTFIELDS], true, 512, JSON_THROW_ON_ERROR);
    if (($payload['chat_id'] ?? null) !== getenv('TELEGRAM_TEST_CHAT')
        || ($payload['protect_content'] ?? null) !== true
        || ($payload['link_preview_options']['is_disabled'] ?? null) !== true
        || isset($payload['parse_mode']) || !is_string($payload['text'] ?? null)) {
        throw new \RuntimeException('Unexpected Telegram payload');
    }
    // Capture only synthetic test content, not the token or request URL.
    $file = tempnam(getenv('TELEGRAM_TEST_CAPTURE'), 'message.');
    file_put_contents($file, json_encode($payload, JSON_THROW_ON_ERROR | JSON_UNESCAPED_UNICODE));
    switch (telegramTestMode()) {
        case 'http':
            $handle->status = 500;
            return '{"ok":false}';
        case 'api':
            $handle->status = 200;
            return '{"ok":false}';
        case 'timeout':
            return false;
        case 'invalid-json':
            $handle->status = 200;
            return 'invalid';
        case 'exception':
            throw new \RuntimeException('Synthetic transport exception ' . getenv('TELEGRAM_TEST_TOKEN') . ' ' . $payload['text']);
        case 'rate-limit':
            $handle->status = 429;
            return '{"ok":false,"parameters":{"retry_after":30}}';
        case 'redirect':
            $handle->status = 302;
            return '{"ok":true}';
        default:
            $handle->status = 200;
            return '{"ok":true}';
    }
}

function curl_getinfo(object $handle, int $option): int
{
    return $handle->status;
}

// Only the synthetic exception branch bypasses the real PHP mail() function;
// all other mail tests exercise a harmless local fake-sendmail executable.
function mail(string $to, string $subject, string $body, array $headers): bool
{
    $path = getenv('MAIL_TEST_MODE');
    if ($path && is_file($path) && trim(file_get_contents($path)) === 'exception') {
        throw new \RuntimeException('Synthetic mail exception ' . $body);
    }
    return \mail($to, $subject, $body, $headers);
}
