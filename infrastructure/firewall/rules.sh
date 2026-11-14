#!/bin/sh
# Linux Docker Engine with iptables backend; run as root in the daemon's network namespace.
# Own chain only. Does not flush DOCKER-USER or modify host INPUT/OUTPUT policy.
set -eu
CHAIN=MUSICHUB_LAB
BLOCK=MUSICHUB_BREAK
ipt() { iptables -w 5 "$@"; }
remove() {
  while ipt -C DOCKER-USER -j "$CHAIN" 2>/dev/null; do ipt -D DOCKER-USER -j "$CHAIN"; done
  ipt -F "$CHAIN" 2>/dev/null || true
  ipt -X "$CHAIN" 2>/dev/null || true
  while ipt -C DOCKER-USER -j "$BLOCK" 2>/dev/null; do ipt -D DOCKER-USER -j "$BLOCK"; done
  ipt -F "$BLOCK" 2>/dev/null || true
  ipt -X "$BLOCK" 2>/dev/null || true
}
case "${1:-show}" in
apply)
  ipt -S DOCKER-USER >/dev/null
  remove
  ipt -N "$CHAIN"
  ipt -A "$CHAIN" -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
  allow() { ipt -A "$CHAIN" -s "$1" -d "$2" -p tcp -m multiport --dports "$3" -j ACCEPT; }
  allow 172.30.60.10 172.30.60.20 80
  allow 172.30.61.10 172.30.61.20 8000
  allow 172.30.61.10 172.30.61.30 8000
  allow 172.30.61.30 172.30.61.20 8000
  for src in 20 30 40 50; do
    allow "172.30.62.$src" 172.30.62.10 5432
    allow "172.30.62.$src" 172.30.62.11 5432
  done
  allow 172.30.62.11 172.30.62.10 5432
  allow 172.30.63.20 172.30.63.10 6379
  for src in 40 50; do
    for dst in 10 11 12; do allow "172.30.64.$src" "172.30.64.$dst" 5672; done
  done
  for src in 10 11 12; do
    for dst in 10 11 12; do
      if [ "$src" != "$dst" ]; then allow "172.30.64.$src" "172.30.64.$dst" 4369,25672; fi
    done
  done
  # Only traffic between MusicHub addresses is denied; unrelated Docker traffic returns.
  for subnet in 60 61 62 63 64; do
    for dst in 60 61 62 63 64; do
      ipt -A "$CHAIN" -s "172.30.$subnet.0/24" -d "172.30.$dst.0/24" -j REJECT
    done
  done
  ipt -A "$CHAIN" -j RETURN
  ipt -I DOCKER-USER 1 -j "$CHAIN"
  ;;
break)
  ipt -S DOCKER-USER >/dev/null
  ipt -N "$BLOCK" 2>/dev/null || true
  ipt -F "$BLOCK"
  ipt -A "$BLOCK" -s 172.30.61.10 -d 172.30.61.20 -p tcp --dport 8000 -j REJECT
  ipt -A "$BLOCK" -j RETURN
  ipt -C DOCKER-USER -j "$BLOCK" 2>/dev/null || ipt -I DOCKER-USER 1 -j "$BLOCK"
  ;;
repair)
  while ipt -C DOCKER-USER -j "$BLOCK" 2>/dev/null; do ipt -D DOCKER-USER -j "$BLOCK"; done
  ipt -F "$BLOCK" 2>/dev/null || true
  ipt -X "$BLOCK" 2>/dev/null || true
  ;;
remove) remove ;;
show)
  ipt -S DOCKER-USER
  ipt -L "$CHAIN" -n -v --line-numbers
  ;;
*) echo 'usage: rules.sh apply|show|break|repair|remove' >&2; exit 2 ;;
esac
