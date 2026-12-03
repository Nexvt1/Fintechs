import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const ROOT = path.resolve(import.meta.dirname, '..');

function read(relPath) {
    return fs.readFileSync(path.join(ROOT, relPath), 'utf8');
}

function hexToRgb(hex) {
    const clean = hex.replace('#', '');
    const full = clean.length === 3
        ? clean.split('').map(c => c + c).join('')
        : clean;
    const num = parseInt(full, 16);
    return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
}

function relativeLuminance([r, g, b]) {
    const [rs, gs, bs] = [r, g, b].map(v => {
        const s = v / 255;
        return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * rs + 0.7152 * gs + 0.0722 * bs;
}

function contrastRatio(hex1, hex2) {
    const l1 = relativeLuminance(hexToRgb(hex1));
    const l2 = relativeLuminance(hexToRgb(hex2));
    const lighter = Math.max(l1, l2);
    const darker = Math.min(l1, l2);
    return (lighter + 0.05) / (darker + 0.05);
}

test('Limpeza: arquivos e pastas desnecessarios foram removidos', () => {
    const removedTargets = [
        'www/supabase.js',
        'Fistu.apk',
        'uploads',
        'static/favicon.png',
        'static/logo_icon_dark.png',
        'www/favicon.png',
        'www/logo_icon_dark.png',
        '.idea',
        '.netlify',
    ];
    for (const rel of removedTargets) {
        assert.equal(
            fs.existsSync(path.join(ROOT, rel)),
            false,
            `Arquivo/pasta desnecessario ainda existe: ${rel}`
        );
    }
});

test('Limpeza: requirements.txt nao contem dependencias nao utilizadas', () => {
    const reqs = read('requirements.txt').toLowerCase();
    for (const unused of ['flask-sqlalchemy', 'psycopg2', 'requests']) {
        assert.equal(reqs.includes(unused), false, `Dependencia nao usada encontrada em requirements.txt: ${unused}`);
    }
});

test('Limpeza: sem referencias legadas ao Supabase nos templates e www/index.html', () => {
    const files = [
        'templates/login.html',
        'templates/admin_login.html',
        'templates/home.html',
        'templates/admin_dashboard.html',
        'www/index.html',
    ];
    for (const rel of files) {
        const content = read(rel);
        assert.equal(
            /supabase/i.test(content),
            false,
            `Referencia legada ao Supabase encontrada em ${rel}`
        );
    }
});

test('Integridade de assets: todos os arquivos estaticos referenciados existem', () => {
    const templateFiles = [
        'templates/login.html',
        'templates/admin_login.html',
        'templates/home.html',
        'templates/admin_dashboard.html',
    ];
    const staticRegex = /url_for\('static',\s*filename='([^']+)'\)/g;
    for (const rel of templateFiles) {
        const html = read(rel);
        for (const match of html.matchAll(staticRegex)) {
            const asset = match[1];
            const fullPath = path.join(ROOT, 'static', asset);
            assert.equal(
                fs.existsSync(fullPath),
                true,
                `Asset ausente referenciado em ${rel}: static/${asset}`
            );
        }
    }

    const wwwHtml = read('www/index.html');
    const wwwAssetRegex = /(?:src|href)="([^"]+)"/g;
    for (const match of wwwHtml.matchAll(wwwAssetRegex)) {
        const ref = match[1];
        if (
            !ref ||
            ref.startsWith('http://') ||
            ref.startsWith('https://') ||
            ref.startsWith('#') ||
            ref.startsWith('javascript:') ||
            ref.startsWith('data:')
        ) {
            continue;
        }
        const fullPath = path.join(ROOT, 'www', ref);
        assert.equal(
            fs.existsSync(fullPath),
            true,
            `Asset ausente referenciado em www/index.html: www/${ref}`
        );
    }
});

test('C.R.A.P. Contraste: paleta oficial atende WCAG AA (>= 4.5:1) para textos', () => {
    const pairs = [
        ['#12372A', '#F3FAF4', 'Pine Shadow sobre Pine Mist'],
        ['#12372A', '#FFFFFF', 'Pine Shadow sobre Branco'],
        ['#2F6B4F', '#FFFFFF', 'Evergreen sobre Branco'],
        ['#F3FAF4', '#091510', 'Pine Mist sobre Deep Forest'],
        ['#BFD8C2', '#091510', 'Snow Sage sobre Deep Forest'],
        ['#F3FAF4', '#12372A', 'Pine Mist sobre Pine Shadow'],
        ['#475569', '#FFFFFF', 'Texto secundario Admin sobre Branco'],
    ];
    for (const [fg, bg, label] of pairs) {
        const ratio = contrastRatio(fg, bg);
        assert.ok(
            ratio >= 4.5,
            `Contraste insuficiente (${ratio.toFixed(2)}:1 < 4.5:1) para ${label} (${fg} vs ${bg})`
        );
    }
});

test('C.R.A.P. Contraste: logos escuras sobre fundos claros e sem senha hardcoded', () => {
    const adminLogin = read('templates/admin_login.html');
    assert.ok(adminLogin.includes("filename='logo_fistu.png'"), 'admin_login.html deve usar logo escura no painel claro');
    assert.equal(adminLogin.includes('value="admin123"'), false, 'admin_login.html nao deve pre-preencher senha no HTML');

    const adminDash = read('templates/admin_dashboard.html');
    assert.ok(adminDash.includes("filename='logo_fistu.png'"), 'admin_dashboard.html deve usar logo escura na sidebar branca');
    assert.equal(adminDash.includes("alert('Função de"), false, 'admin_dashboard.html nao deve ter alertas placeholder');
});

test('C.R.A.P. Repeticao e Consolidacao: tokens oficiais presentes e media queries consolidadas', () => {
    const cssFiles = [
        'static/login.css',
        'static/home.css',
        'static/admin_dashboard.css',
        'www/style.css',
    ];
    for (const rel of cssFiles) {
        const css = read(rel);
        for (const token of ['--pine-shadow', '--evergreen', '--snow-sage', '--pine-mist']) {
            assert.ok(css.includes(token), `Token de paleta ausente em ${rel}: ${token}`);
        }
        const media768Count = (css.match(/@media\s*\(\s*max-width:\s*768px\s*\)/g) || []).length;
        assert.ok(
            media768Count <= 1,
            `${rel} ainda possui ${media768Count} blocos @media (max-width: 768px) duplicados`
        );
    }
});

test('C.R.A.P. Alinhamento & Responsividade: viewport e media queries presentes', () => {
    const htmlFiles = [
        'templates/login.html',
        'templates/admin_login.html',
        'templates/home.html',
        'templates/admin_dashboard.html',
        'www/index.html',
    ];
    for (const rel of htmlFiles) {
        const html = read(rel);
        assert.ok(html.includes('name="viewport"'), `Meta viewport ausente em ${rel}`);
    }
    for (const rel of ['static/login.css', 'static/home.css', 'static/admin_dashboard.css', 'www/style.css']) {
        assert.ok(read(rel).includes('@media'), `Nenhuma regra responsiva @media encontrada em ${rel}`);
    }
});

test('Qualidade JS: static/script.js possui sintaxe valida', () => {
    execFileSync(process.execPath, ['--check', path.join(ROOT, 'static/script.js')]);
});
