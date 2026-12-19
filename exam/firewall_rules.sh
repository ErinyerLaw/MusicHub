#!/bin/sh
set -eu
CHAIN=MUSICHUB_EXAM
BREAK=MUSICHUB_EXAM_BREAK
ipt() { iptables -w 5 "$@"; }
clean() { while ipt -C DOCKER-USER -j "$1" 2>/dev/null; do ipt -D DOCKER-USER -j "$1"; done; ipt -F "$1" 2>/dev/null || true; ipt -X "$1" 2>/dev/null || true; }
case "${1:-show}" in
apply)
 clean "$CHAIN"; clean "$BREAK"
 ipt -N "$CHAIN"
 ipt -A "$CHAIN" -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.60.10/32 -d 172.28.60.20/32 -p tcp -m multiport --dports 80 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.60.30/32 -d 172.28.60.20/32 -p tcp -m multiport --dports 9110 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.61.10/32 -d 172.28.61.15/32 -p tcp -m multiport --dports 8080 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.61.10/32 -d 172.28.61.30/32 -p tcp -m multiport --dports 8000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.61.10/32 -d 172.28.61.40/32 -p tcp -m multiport --dports 8000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.61.15/32 -d 172.28.61.50/32 -p tcp -m multiport --dports 32081,32082 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.61.30/32 -d 172.28.61.15/32 -p tcp -m multiport --dports 8080 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.61.30/32 -d 172.28.61.40/32 -p tcp -m multiport --dports 8000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.61.5/32 -d 172.28.61.10/32 -p tcp -m multiport --dports 80 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.61.50/32 -d 172.28.61.40/32 -p tcp -m multiport --dports 8000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.61.60/32 -d 172.28.61.50/32 -p tcp -m multiport --dports 6443 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.61.90/32 -d 172.28.61.10/32 -p tcp -m multiport --dports 80 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.61.90/32 -d 172.28.61.15/32 -p tcp -m multiport --dports 8080 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.11/32 -d 172.28.62.10/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.12/32 -d 172.28.62.10/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.12/32 -d 172.28.62.11/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.13/32 -d 172.28.62.10/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.13/32 -d 172.28.62.11/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.13/32 -d 172.28.62.12/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.30/32 -d 172.28.62.10/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.30/32 -d 172.28.62.11/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.30/32 -d 172.28.62.12/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.30/32 -d 172.28.62.13/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.30/32 -d 172.28.62.60/32 -p tcp -m multiport --dports 8000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.40/32 -d 172.28.62.10/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.40/32 -d 172.28.62.11/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.40/32 -d 172.28.62.12/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.40/32 -d 172.28.62.13/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.50/32 -d 172.28.62.10/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.50/32 -d 172.28.62.11/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.50/32 -d 172.28.62.12/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.50/32 -d 172.28.62.13/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.60/32 -d 172.28.62.10/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.60/32 -d 172.28.62.11/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.60/32 -d 172.28.62.12/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.60/32 -d 172.28.62.13/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.70/32 -d 172.28.62.10/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.70/32 -d 172.28.62.11/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.70/32 -d 172.28.62.12/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.70/32 -d 172.28.62.13/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.70/32 -d 172.28.62.60/32 -p tcp -m multiport --dports 8000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.80/32 -d 172.28.62.10/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.80/32 -d 172.28.62.11/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.80/32 -d 172.28.62.12/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.80/32 -d 172.28.62.13/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.81/32 -d 172.28.62.10/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.81/32 -d 172.28.62.11/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.81/32 -d 172.28.62.12/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.81/32 -d 172.28.62.13/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.82/32 -d 172.28.62.10/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.82/32 -d 172.28.62.11/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.82/32 -d 172.28.62.12/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.82/32 -d 172.28.62.13/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.83/32 -d 172.28.62.10/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.83/32 -d 172.28.62.11/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.83/32 -d 172.28.62.12/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.62.83/32 -d 172.28.62.13/32 -p tcp -m multiport --dports 5432 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.63.30/32 -d 172.28.63.10/32 -p tcp -m multiport --dports 6379 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.63.40/32 -d 172.28.63.10/32 -p tcp -m multiport --dports 6379 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.10/32 -d 172.28.64.11/32 -p tcp -m multiport --dports 4369,25672,35672:35682 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.10/32 -d 172.28.64.12/32 -p tcp -m multiport --dports 4369,25672,35672:35682 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.11/32 -d 172.28.64.10/32 -p tcp -m multiport --dports 4369,25672,35672:35682 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.11/32 -d 172.28.64.12/32 -p tcp -m multiport --dports 4369,25672,35672:35682 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.12/32 -d 172.28.64.10/32 -p tcp -m multiport --dports 4369,25672,35672:35682 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.12/32 -d 172.28.64.11/32 -p tcp -m multiport --dports 4369,25672,35672:35682 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.40/32 -d 172.28.64.10/32 -p tcp -m multiport --dports 5672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.40/32 -d 172.28.64.11/32 -p tcp -m multiport --dports 5672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.40/32 -d 172.28.64.12/32 -p tcp -m multiport --dports 5672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.50/32 -d 172.28.64.10/32 -p tcp -m multiport --dports 5672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.50/32 -d 172.28.64.11/32 -p tcp -m multiport --dports 5672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.50/32 -d 172.28.64.12/32 -p tcp -m multiport --dports 5672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.90/32 -d 172.28.64.10/32 -p tcp -m multiport --dports 15672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.90/32 -d 172.28.64.11/32 -p tcp -m multiport --dports 15672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.64.90/32 -d 172.28.64.12/32 -p tcp -m multiport --dports 15672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.65.0/24 -d 172.28.65.10/32 -p tcp -m multiport --dports 443,9443 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.10/32 -d 172.28.66.15/32 -p tcp -m multiport --dports 8080 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.10/32 -d 172.28.66.30/32 -p tcp -m multiport --dports 8000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.10/32 -d 172.28.66.40/32 -p tcp -m multiport --dports 8000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.101/32 -p tcp -m multiport --dports 3000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.102/32 -p tcp -m multiport --dports 9100 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.103/32 -p tcp -m multiport --dports 8080 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.104/32 -p tcp -m multiport --dports 9121 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.105/32 -p tcp -m multiport --dports 9187 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.106/32 -p tcp -m multiport --dports 9187 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.107/32 -p tcp -m multiport --dports 9187 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.108/32 -p tcp -m multiport --dports 9187 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.109/32 -p tcp -m multiport --dports 9113 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.11/32 -p tcp -m multiport --dports 15692 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.110/32 -p tcp -m multiport --dports 9113 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.111/32 -p tcp -m multiport --dports 9113 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.112/32 -p tcp -m multiport --dports 9400 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.12/32 -p tcp -m multiport --dports 15692 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.13/32 -p tcp -m multiport --dports 15692 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.15/32 -p tcp -m multiport --dports 8404 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.154/32 -p tcp -m multiport --dports 9300 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.30/32 -p tcp -m multiport --dports 8000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.40/32 -p tcp -m multiport --dports 8000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.50/32 -p tcp -m multiport --dports 6443,32081,32082 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.70/32 -p tcp -m multiport --dports 8001 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.100/32 -d 172.28.66.80/32 -p tcp -m multiport --dports 8001 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.101/32 -d 172.28.66.100/32 -p tcp -m multiport --dports 9090 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.109/32 -d 172.28.66.10/32 -p tcp -m multiport --dports 9110 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.11/32 -d 172.28.66.12/32 -p tcp -m multiport --dports 4369,25672,35672:35682 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.11/32 -d 172.28.66.13/32 -p tcp -m multiport --dports 4369,25672,35672:35682 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.111/32 -d 172.28.66.5/32 -p tcp -m multiport --dports 9110 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.112/32 -d 172.28.66.150/32 -p tcp -m multiport --dports 9200 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.112/32 -d 172.28.66.151/32 -p tcp -m multiport --dports 9600 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.112/32 -d 172.28.66.152/32 -p tcp -m multiport --dports 5601 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.112/32 -d 172.28.66.153/32 -p tcp -m multiport --dports 5066 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.12/32 -d 172.28.66.11/32 -p tcp -m multiport --dports 4369,25672,35672:35682 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.12/32 -d 172.28.66.13/32 -p tcp -m multiport --dports 4369,25672,35672:35682 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.13/32 -d 172.28.66.11/32 -p tcp -m multiport --dports 4369,25672,35672:35682 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.13/32 -d 172.28.66.12/32 -p tcp -m multiport --dports 4369,25672,35672:35682 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.15/32 -d 172.28.66.50/32 -p tcp -m multiport --dports 32081,32082 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.151/32 -d 172.28.66.150/32 -p tcp -m multiport --dports 9200 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.152/32 -d 172.28.66.150/32 -p tcp -m multiport --dports 9200 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.153/32 -d 172.28.66.151/32 -p tcp -m multiport --dports 5044 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.154/32 -d 172.28.66.150/32 -p tcp -m multiport --dports 9200 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.30/32 -d 172.28.66.15/32 -p tcp -m multiport --dports 8080 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.30/32 -d 172.28.66.40/32 -p tcp -m multiport --dports 8000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.5/32 -d 172.28.66.10/32 -p tcp -m multiport --dports 80 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.5/32 -d 172.28.66.100/32 -p tcp -m multiport --dports 9090 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.5/32 -d 172.28.66.101/32 -p tcp -m multiport --dports 3000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.5/32 -d 172.28.66.152/32 -p tcp -m multiport --dports 5601 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.5/32 -d 172.28.66.154/32 -p tcp -m multiport --dports 9300 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.50/32 -d 172.28.66.40/32 -p tcp -m multiport --dports 8000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.60/32 -d 172.28.66.50/32 -p tcp -m multiport --dports 6443 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.70/32 -d 172.28.66.11/32 -p tcp -m multiport --dports 5672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.70/32 -d 172.28.66.12/32 -p tcp -m multiport --dports 5672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.70/32 -d 172.28.66.13/32 -p tcp -m multiport --dports 5672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.80/32 -d 172.28.66.11/32 -p tcp -m multiport --dports 5672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.80/32 -d 172.28.66.12/32 -p tcp -m multiport --dports 5672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.80/32 -d 172.28.66.13/32 -p tcp -m multiport --dports 5672 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.90/32 -d 172.28.66.100/32 -p tcp -m multiport --dports 9090 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.90/32 -d 172.28.66.101/32 -p tcp -m multiport --dports 3000 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.90/32 -d 172.28.66.150/32 -p tcp -m multiport --dports 9200 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.90/32 -d 172.28.66.152/32 -p tcp -m multiport --dports 5601 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.66.90/32 -d 172.28.66.154/32 -p tcp -m multiport --dports 9300 -j ACCEPT
 ipt -A "$CHAIN" -s 172.28.60.0/24 -d 172.28.60.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.60.0/24 -d 172.28.61.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.60.0/24 -d 172.28.62.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.60.0/24 -d 172.28.63.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.60.0/24 -d 172.28.64.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.60.0/24 -d 172.28.65.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.60.0/24 -d 172.28.66.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.61.0/24 -d 172.28.60.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.61.0/24 -d 172.28.61.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.61.0/24 -d 172.28.62.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.61.0/24 -d 172.28.63.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.61.0/24 -d 172.28.64.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.61.0/24 -d 172.28.65.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.61.0/24 -d 172.28.66.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.62.0/24 -d 172.28.60.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.62.0/24 -d 172.28.61.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.62.0/24 -d 172.28.62.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.62.0/24 -d 172.28.63.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.62.0/24 -d 172.28.64.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.62.0/24 -d 172.28.65.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.62.0/24 -d 172.28.66.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.63.0/24 -d 172.28.60.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.63.0/24 -d 172.28.61.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.63.0/24 -d 172.28.62.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.63.0/24 -d 172.28.63.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.63.0/24 -d 172.28.64.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.63.0/24 -d 172.28.65.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.63.0/24 -d 172.28.66.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.64.0/24 -d 172.28.60.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.64.0/24 -d 172.28.61.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.64.0/24 -d 172.28.62.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.64.0/24 -d 172.28.63.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.64.0/24 -d 172.28.64.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.64.0/24 -d 172.28.65.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.64.0/24 -d 172.28.66.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.65.0/24 -d 172.28.60.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.65.0/24 -d 172.28.61.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.65.0/24 -d 172.28.62.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.65.0/24 -d 172.28.63.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.65.0/24 -d 172.28.64.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.65.0/24 -d 172.28.65.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.65.0/24 -d 172.28.66.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.66.0/24 -d 172.28.60.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.66.0/24 -d 172.28.61.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.66.0/24 -d 172.28.62.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.66.0/24 -d 172.28.63.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.66.0/24 -d 172.28.64.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.66.0/24 -d 172.28.65.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -s 172.28.66.0/24 -d 172.28.66.0/24 -j REJECT --reject-with icmp-port-unreachable
 ipt -A "$CHAIN" -j RETURN
 ipt -I DOCKER-USER 1 -j "$CHAIN"
 ;;
break)
 clean "$BREAK"; ipt -N "$BREAK"
 ipt -A "$BREAK" -s 172.28.61.10 -d 172.28.61.15 -p tcp --dport 8080 -j REJECT
 ipt -A "$BREAK" -j RETURN
 ipt -I DOCKER-USER 1 -j "$BREAK"
 ;;
repair) clean "$BREAK" ;;
remove) clean "$BREAK"; clean "$CHAIN" ;;
show) ipt -S DOCKER-USER; ipt -L "$CHAIN" -n -v --line-numbers ;;
dump) iptables-save; ip6tables-save ;;
*) exit 2 ;;
esac
