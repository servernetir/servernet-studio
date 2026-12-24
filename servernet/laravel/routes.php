<?php

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Route;
use Illuminate\Support\Facades\RateLimiter;

Route::match(['get', 'post'], '/', function (Request $request) {
    $site = app('publication');
    $release = $site['release'];
    $lang = $site['lang'];
    $inbox = $request->query('inbox') === '1';
    $text = $site['labels'];
    $db = DB::connection();
    $db->statement('CREATE TABLE IF NOT EXISTS inquiries(id INTEGER PRIMARY KEY, name TEXT, reply TEXT, message TEXT, sent TEXT)');
    $root = '/'.($inbox ? '?inbox=1' : '');
    if ($request->isMethod('post')) {
        $limit = 'form:'.($inbox ? 'login' : 'lead').':'.$request->ip();
        abort_if(RateLimiter::tooManyAttempts($limit, 8), 429);
        RateLimiter::hit($limit, 300);
        if ($inbox) {
            $request->session()->invalidate();
            $request->session()->regenerateToken();
            if (is_string($request->input('pin')) && hash_equals($site['owner'], hash('sha256', $request->input('pin')))) {
                $request->session()->put('owner', $release);
            }
            return redirect($root, 303);
        }
        $fields = $request->validate([
            'name' => 'required|string|max:100', 'reply' => 'required|string|max:180',
            'message' => 'required|string|max:2000', 'url' => 'prohibited',
        ]);
        unset($fields['url']);
        $db->table('inquiries')->insert($fields + ['sent' => gmdate('Y-m-d H:i:s')]);
        return redirect('/#contact', 303)->with('received', true);
    }
    if ($inbox) {
        $html = '<!doctype html><html lang="'.$lang.'" dir="'.(in_array($lang, ['fa', 'ar']) ? 'rtl' : 'ltr').'">'
            .'<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            .'<title>'.e($text['inbox']).'</title><style>body{max-width:48rem;margin:5vh auto;padding:1rem;font:16px/1.8 system-ui;color:#19273e}'
            .'article{padding:1.4rem;margin:1rem 0;border-radius:20px;background:#f0f5fb;overflow-wrap:anywhere}input,button{padding:.75rem;border-radius:12px;border:1px solid #afbecd}'
            .'button{background:#19273e;color:white;cursor:pointer}</style><h1>'.e($text['inbox']).'</h1><form method="post">'.csrf_field();
        if ($request->session()->get('owner') !== $release) {
            $html .= '<input name="pin" type="password" aria-label="PIN" autofocus required> <button>'.e($text['login']).'</button></form>';
        } else {
            $html .= '<button>'.e($text['exit']).'</button></form>';
            $page = max(1, min(1000000, (int) $request->query('p', 1)));
            $items = $db->table('inquiries')->latest('id')->offset(($page - 1) * 30)->limit(31)->get();
            foreach ($items->take(30) as $row) {
                $html .= '<article><small>'.e($row->sent).' UTC</small><h2>'.e($row->name).'</h2><bdi>'.e($row->reply)
                    .'</bdi><p>'.nl2br(e($row->message)).'</p></article>';
            }
            if ($page > 1) $html .= '<a href="?inbox=1&amp;p='.($page-1).'">−</a> ';
            if (count($items) > 30) $html .= '<a href="?inbox=1&amp;p='.($page+1).'">+</a>';
        }
        $html .= '</html>';
    } else {
        $status = session('received') ? $text['ok'] : (session('errors') ? $text['error'] : '');
        $html = strtr($site['page'], ['<!--csrf-->' => csrf_field(),
            '<!--status-->' => $status ? '<p role="status">'.e($status).'</p>' : '']);
    }
    return response($html, 200, [
        'X-ServerNet-Site' => $release, 'Cache-Control' => 'private, no-store', 'Referrer-Policy' => 'no-referrer',
        'Content-Security-Policy' => "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
        'X-Content-Type-Options' => 'nosniff', 'X-Frame-Options' => 'DENY',
    ]);
});
