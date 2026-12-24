<?php

use Illuminate\Foundation\Application;
use Illuminate\Foundation\Configuration\Exceptions;
use Illuminate\Foundation\Configuration\Middleware;
use Illuminate\Http\Request;

define('LARAVEL_START', microtime(true));
require __DIR__.'/vendor/autoload.php';

$app = Application::configure(basePath: __DIR__)
    ->withRouting(web: __DIR__.'/routes.php')
    ->withMiddleware(fn (Middleware $m) => $m->preventRequestForgery())
    ->withExceptions(fn (Exceptions $e) => null)
    ->create();
$app->afterBootstrapping(Illuminate\Foundation\Bootstrap\LoadConfiguration::class, function ($app) {
    $app['config']->set([
        'app.key' => trim(file_get_contents(__DIR__.'/.key')),
        'app.debug' => false, 'app.env' => 'production',
        'session.driver' => 'file', 'session.http_only' => true, 'session.secure' => true,
        'session.cookie' => '__Host-snsite', 'session.same_site' => 'lax',
        'cache.default' => 'file', 'database.default' => 'sqlite',
        'database.connections.sqlite.database' => dirname(__DIR__).'/messages.sqlite',
        'database.connections.sqlite.url' => null, 'database.connections.sqlite.busy_timeout' => 4000,
    ]);
});
if (PHP_SAPI === 'cli') {
    return $app;
}
$app->instance('publication', $site + ['release' => $release]);
$app->handleRequest(Request::capture());
