<?php
// The panel substitutes only its own hex digests and integer part count. No user PHP or command runner.
ini_set('display_errors', '0');
umask(0077);
$home = dirname(__DIR__);
$version = 'SN_VERSION';
$bundle = 'SN_BUNDLE';
$parts = SN_PARTS;
$release = 'SN_RELEASE';
$instance = 'SN_INSTANCE';
$private = $home.'/.sn-site-'.$instance;
$root = $private.'/app-'.$bundle;
$manifest = $home.'/.sn-'.$release.'.json';
$ready = static function ($value) {
    if (!$value) {
        throw new RuntimeException('Site installation unavailable');
    }
};
try {
    $ready(PHP_VERSION_ID >= 80300 && extension_loaded('pdo_sqlite') && extension_loaded('mbstring'));
    $ready(realpath(__DIR__) === $home.'/public_html' && !is_link($manifest));
    $raw = file_get_contents($manifest);
    $ready(hash_equals($version, hash('sha256', $raw)));
    $site = json_decode($raw, true, 6, JSON_THROW_ON_ERROR);
    $ready(is_dir($private) || mkdir($private, 0700) || is_dir($private));
    $ready(realpath($private) === $private);
    if (!is_file($root.'/site.php')) {
        $mutex = fopen($private.'/install.lock', 'c');
        $ready($mutex && flock($mutex, LOCK_EX));
        if (!is_file($root.'/site.php')) {
            $tmp = $private.'/.new-'.bin2hex(random_bytes(12));
            $ready(mkdir($tmp, 0700));
            $file = fopen($tmp.'.zip', 'xb');
            for ($i = 0; $i < $parts; ++$i) {
                $part = $home.'/.sn-'.$release.'-'.$i.'.b64';
                $ready(!is_link($part));
                $bytes = base64_decode(file_get_contents($part), true);
                $ready(is_string($bytes) && fwrite($file, $bytes) === strlen($bytes));
            }
            fclose($file);
            $ready(hash_equals($bundle, hash_file('sha256', $tmp.'.zip')));
            $zip = new ZipArchive;
            $ready($zip->open($tmp.'.zip') === true && $zip->extractTo($tmp));
            $zip->close();
            unlink($tmp.'.zip');
            foreach (['bootstrap/cache', 'storage/framework/cache/data', 'storage/framework/sessions',
                      'storage/framework/views', 'storage/logs', 'storage/app/private', 'resources/views', 'app'] as $dir) {
                $ready(mkdir($tmp.'/'.$dir, 0700, true));
            }
            $ready(file_put_contents($tmp.'/.key', 'base64:'.base64_encode(random_bytes(32))) === 51);
            $ready(is_file($private.'/messages.sqlite') || touch($private.'/messages.sqlite'));
            $ready(rename($tmp, $root));
        }
        fclose($mutex);
    }
    $ready(realpath($root) === $root && realpath($private.'/messages.sqlite') === $private.'/messages.sqlite');
    require $root.'/site.php';
} catch (Throwable $e) {
    http_response_code(503);
    header('Cache-Control: no-store');
    echo 'Site unavailable';
}
