#!/usr/bin/env bash
# 727: Binance uchun alohida chiquvchi IP — kichik uzatuvchi server (Ubuntu 22.04/24.04, 512 MB yetarli, Singapur).
#   sudo bash bnproxy.sh
# Faqat *.binance.com:443 ga, faqat parol bilan va faqat asosiy relay IP'laridan. TLS relay bilan Binance orasida —
# kalit va so'rov mazmuni bu serverda ko'rinmaydi, jurnal yozilmaydi. Qayta ishga tushirilsa parol yangilanadi.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "sudo bilan ishga tushiring"; exit 1; }
RELAY_IPS=${RELAY_IPS:-"208.77.246.240 208.77.246.241 208.77.246.242"}
PORT=${PORT:-3128}
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq squid apache2-utils unattended-upgrades curl openssl >/dev/null
PASS=$(openssl rand -hex 24)
printf '%s' "$PASS" | htpasswd -i -c -B /etc/squid/bnpass relay 2>/dev/null
chown root:proxy /etc/squid/bnpass; chmod 640 /etc/squid/bnpass
cat > /etc/squid/squid.conf <<C
http_port $PORT
auth_param basic program /usr/lib/squid/basic_ncsa_auth /etc/squid/bnpass
auth_param basic realm relay
auth_param basic credentialsttl 12 hours
acl relay_ip src $RELAY_IPS
acl login proxy_auth REQUIRED
acl binance dstdomain .binance.com
acl https port 443
acl CONNECT method CONNECT
http_access deny !relay_ip
http_access deny !CONNECT
http_access deny !https
http_access deny !binance
http_access allow login
http_access deny all
cache deny all
cache_mem 8 MB
access_log none
via off
forwarded_for delete
shutdown_lifetime 3 seconds
C
squid -k parse >/dev/null 2>&1 || { echo "squid sozlamasi xato"; squid -k parse; exit 1; }
systemctl enable squid >/dev/null 2>&1; systemctl restart squid
IP=$(curl -4 -s -m 10 https://checkip.amazonaws.com || true)
echo "Binance javobi (200 bo'lishi kerak): $(curl -s -m 10 -o /dev/null -w '%{http_code}' https://fapi.binance.com/fapi/v1/ping || true)"
echo
echo "Server panelida $PORT/TCP portini oching. Keyin Railway'da (bu qatorlarni chatga yubormang):"
echo "  cex  → BN_PROXY_URL = http://relay:$PASS@${IP:-SERVER_IP}:$PORT"
echo "  web  → BN_PROXY_IP  = ${IP:-SERVER_IP}"
