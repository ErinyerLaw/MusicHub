"""Generate an explicit connection matrix for only the isolated exam subnets."""
from pathlib import Path
import yaml
root=Path(__file__).resolve().parent
services=yaml.safe_load((root/'compose.yaml').read_text())['services']
pairs=[]
pairs.append(('172.28.65.0/24','172.28.65.10','443,9443'))
def permit(src,dst,ports):
    a=services[src]['networks'];b=services[dst]['networks']
    for network in a.keys() & b.keys():
        pairs.append((a[network]['ipv4_address'],b[network]['ipv4_address'],str(ports)))
permit('waf','gateway','80');permit('waf','grafana','3000');permit('waf','kibana','5601')
permit('waf','prometheus','9090');permit('waf','security-alerts','9300')
permit('gateway','frontend','80');permit('gateway','haproxy','8080');permit('gateway','playlist','8000');permit('gateway','auth','8000')
permit('playlist','haproxy','8080');permit('playlist','auth','8000');permit('k3s','auth','8000')
permit('haproxy','k3s','32081,32082');permit('pod-logs','k3s','6443')
for source in ['auth','playlist','publisher','worker','k3s','pg-exporter','standby-exporter','replacement-exporter','replica-exporter']:
    for target in ['postgres','standby','replacement','replica']:permit(source,target,'5432')
for source in ['replacement','replica']:
    for target in ['postgres','standby','replacement']:
        if source!=target:permit(source,target,'5432')
permit('standby','postgres','5432');permit('k3s','redis','6379');permit('redis-exporter','redis','6379')
for source in ['publisher','worker']:
    for target in ['rabbit1','rabbit2','rabbit3']:permit(source,target,'5672')
for source in ['rabbit1','rabbit2','rabbit3']:
    for target in ['rabbit1','rabbit2','rabbit3']:
        if source!=target:permit(source,target,'4369,25672,35672:35682')
for target,ports in [('auth','8000'),('playlist','8000'),('publisher','8001'),('worker','8001'),
    ('k3s','6443,32081,32082'),('pg-exporter','9187'),('standby-exporter','9187'),('replacement-exporter','9187'),('replica-exporter','9187'),('redis-exporter','9121'),
    ('nginx-exporter','9113'),('frontend-exporter','9113'),('waf-exporter','9113'),('node-exporter','9100'),
    ('cadvisor','8080'),('haproxy','8404'),('rabbit1','15692'),('rabbit2','15692'),('rabbit3','15692'),('security-alerts','9300')]:
    permit('prometheus',target,ports)
permit('prometheus','elk-exporter','9400');permit('prometheus','grafana','3000')
for dst,port in [('elasticsearch','9200'),('logstash','9600'),('kibana','5601'),('filebeat','5066')]:
    permit('elk-exporter',dst,port)
permit('grafana','prometheus','9090')
for src,dst in [('nginx-exporter','gateway'),('frontend-exporter','frontend'),('waf-exporter','waf')]:permit(src,dst,'9110')
permit('filebeat','logstash','5044');permit('logstash','elasticsearch','9200');permit('kibana','elasticsearch','9200');permit('security-alerts','elasticsearch','9200')
# A named diagnostic client has access only to HTTP entry points and read-only telemetry.
pairs += [('172.28.61.90','172.28.61.10','80'),('172.28.61.90','172.28.61.15','8080'),
          ('172.28.66.90','172.28.66.100','9090'),('172.28.66.90','172.28.66.150','9200'),
          ('172.28.66.90','172.28.66.152','5601'),('172.28.66.90','172.28.66.101','3000'),
          ('172.28.66.90','172.28.66.154','9300')]
for ip in (10,11,12):pairs.append(('172.28.64.90',f'172.28.64.{ip}','15672'))
lines=['#!/bin/sh','set -eu','CHAIN=MUSICHUB_EXAM','BREAK=MUSICHUB_EXAM_BREAK',
       'ipt() { iptables -w 5 "$@"; }',
       'clean() { while ipt -C DOCKER-USER -j "$1" 2>/dev/null; do ipt -D DOCKER-USER -j "$1"; done; ipt -F "$1" 2>/dev/null || true; ipt -X "$1" 2>/dev/null || true; }',
       'case "${1:-show}" in','apply)',' clean "$CHAIN"; clean "$BREAK"',' ipt -N "$CHAIN"',
       ' ipt -A "$CHAIN" -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT']
for src,dst,ports in sorted(set(pairs)):
    source=src if '/' in src else src+'/32'
    lines.append(f' ipt -A "$CHAIN" -s {source} -d {dst}/32 -p tcp -m multiport --dports {ports} -j ACCEPT')
for a in range(60,67):
    for b in range(60,67):
        lines.append(f' ipt -A "$CHAIN" -s 172.28.{a}.0/24 -d 172.28.{b}.0/24 -j REJECT --reject-with icmp-port-unreachable')
lines += [' ipt -A "$CHAIN" -j RETURN',' ipt -I DOCKER-USER 1 -j "$CHAIN"',' ;;','break)',
          ' clean "$BREAK"; ipt -N "$BREAK"',
          ' ipt -A "$BREAK" -s 172.28.61.10 -d 172.28.61.15 -p tcp --dport 8080 -j REJECT',
          ' ipt -A "$BREAK" -j RETURN',' ipt -I DOCKER-USER 1 -j "$BREAK"',' ;;',
          'repair) clean "$BREAK" ;;','remove) clean "$BREAK"; clean "$CHAIN" ;;',
          'show) ipt -S DOCKER-USER; ipt -L "$CHAIN" -n -v --line-numbers ;;',
          'dump) iptables-save; ip6tables-save ;;','*) exit 2 ;;','esac']
(root/'firewall_rules.sh').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(f'Generated {len(set(pairs))} allow rules and 49 deny rules')
