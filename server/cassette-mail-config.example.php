<?php
// Copy outside the public document root as cassette-mail-config.php.
// Fill locally. Do not commit the real file or upload it to public_html.
return [
    'from' => 'sender@example.com',
    'to' => ['recipient@example.com'],
    'origins' => ['https://cassette.by', 'https://www.cassette.by'],
];
