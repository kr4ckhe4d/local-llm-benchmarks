#!/usr/bin/env bash
# Build the research site and publish it to the VM, served by nginx on :6699.
#   site/deploy.sh                 # build + rsync + (first time) nginx vhost
set -euo pipefail
HOST="${HOST:-ubuntu@140.238.207.12}"
PORT="${PORT:-6699}"
WEBROOT="/var/www/llm-research"
cd "$(dirname "$0")/.."

python3 site/build.py

ssh "$HOST" "sudo mkdir -p $WEBROOT && sudo chown \$(id -u):\$(id -g) $WEBROOT"
rsync -az --delete site/dist/ "$HOST:$WEBROOT/"

ssh "$HOST" "sudo tee /etc/nginx/sites-available/llm-research >/dev/null" <<NGINX
server {
    listen $PORT;
    listen [::]:$PORT;
    server_name _;
    root $WEBROOT;
    index index.html;
    charset utf-8;

    gzip on;
    gzip_types text/plain text/css application/javascript application/json image/svg+xml;
    gzip_min_length 1024;

    # Search results should be the write-ups, models and demo pages, so the evidence behind
    # them is noindex: still crawled (links count), never listed. ^~ stops the extension
    # regex below from taking these paths, which used to serve raw .html/.js as live pages.
    # raw evidence files are plain text whatever their extension
    location ^~ /raw/ {
        types { image/png png; image/jpeg jpg jpeg; image/svg+xml svg; application/json json; }
        default_type text/plain;
        add_header X-Content-Type-Options nosniff;
        add_header Cache-Control "no-cache";
        add_header X-Robots-Tag "noindex" always;
    }
    # the demo apps as served inside their pages (/pagoda, /boids)
    location ^~ /demo/ {
        add_header Cache-Control "no-cache";
        add_header X-Robots-Tag "noindex" always;
        try_files \$uri \$uri/index.html =404;
    }
    # the raw-file browser: an app route, but each page is one evidence file
    location ~ ^/files(/|\$) {
        add_header Cache-Control "no-cache";
        add_header X-Robots-Tag "noindex" always;
        try_files /index.html =404;
    }
    location ~ \.(json|js|css|xml|txt|html)$ { add_header Cache-Control "no-cache"; }
    # app routes: a prebuilt page (dist/<route>/index.html) if build.py wrote one, else the
    # app shell; keep the prefixes in sync with ROUTE_KINDS in assets/app.js
    location ~ ^/(doc|models|model|code|kld|strata|projects|densemoe|strata-oss|arc|pagoda|boids|coast-road|lanka-village|airport|warrior|characters|agent)(/|\$) {
        add_header Cache-Control "no-cache";
        try_files \$uri/index.html /index.html;
    }
    # everything else is a real file or a real 404 (no soft-404 app shell)
    location / {
        add_header Cache-Control "no-cache";
        try_files \$uri \$uri/index.html =404;
    }
    error_page 404 /404.html;
}
NGINX
ssh "$HOST" "sudo ln -sf /etc/nginx/sites-available/llm-research /etc/nginx/sites-enabled/llm-research && sudo nginx -t && sudo systemctl reload nginx"
echo "deployed: http://${HOST#*@}:$PORT/"
