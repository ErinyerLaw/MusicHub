-- Three explicit HTTP security rules. No trust in client-supplied forwarding headers.
local json = require 'cjson.safe'
local function blocked(status, rule)
    ngx.log(ngx.WARN, json.encode({event='security_block',severity='warning',rule=rule,client_ip=ngx.var.remote_addr}))
    ngx.status = status
    ngx.header.content_type = 'application/json'
    ngx.say(json.encode({error='Request blocked',rule=rule}))
    return ngx.exit(status)
end
local function number(ip)
    local a,b,c,d=ip:match('^(%d+)%.(%d+)%.(%d+)%.(%d+)$')
    if not a then return nil end
    return tonumber(a)*16777216+tonumber(b)*65536+tonumber(c)*256+tonumber(d)
end
local function matches(ip, list)
    local n=number(ip)
    if not n then return false end
    for item in string.gmatch(list,'[^,]+') do
        local net,bits=item:match('^%s*([%d%.]+)/(%d+)%s*$')
        if not net then net=item; bits='32' end
        local nn=number(net); local b=tonumber(bits)
        if nn and b and b>=0 and b<=32 then
            local divisor=2^(32-b)
            if math.floor(n/divisor)==math.floor(nn/divisor) then return true end
        end
    end
    return false
end
local ip=ngx.var.remote_addr
if matches(ip, os.getenv('ACL_DENY') or '') then return blocked(403,'ACL_DENY') end
if not matches(ip, os.getenv('ACL_ALLOW') or '127.0.0.1/32') then return blocked(403,'ACL_NOT_ALLOWED') end
-- The separate localhost management listener is TLS + IP ACL + operator login.
-- MusicHub's ten-request quota applies to its application listener, not dashboards.
if ngx.var.server_port=='9443' then
    local header=ngx.req.get_headers()['authorization'] or ''
    local encoded=header:match('^Basic%s+(.+)$')
    local supplied=encoded and ngx.decode_base64(encoded) or ''
    local expected='ops:' .. (os.getenv('OPS_PASSWORD') or '')
    if supplied~=expected or expected=='ops:' then
        ngx.header['WWW-Authenticate']='Basic realm="MusicHub Operations"'
        return blocked(401,'OPS_LOGIN_REQUIRED')
    end
    return
end

-- Sliding window: at most ten admitted requests from an address in any 60 seconds.
-- The lock makes read/modify/write atomic across nginx workers.
local lock=require('resty.lock'):new('locks',{timeout=0.1,exptime=1})
local elapsed,err=lock:lock(ip)
if not elapsed then return blocked(503,'RATE_LOCK') end
local now=ngx.now()
local timestamps=json.decode(ngx.shared.requests:get(ip) or '[]') or {}
local recent={}
for _,t in ipairs(timestamps) do if now-t<60 then recent[#recent+1]=t end end
if #recent>=10 then
    lock:unlock()
    ngx.header['Retry-After']='60'
    return blocked(429,'RATE_10_PER_MINUTE')
end
recent[#recent+1]=now
local ok=ngx.shared.requests:set(ip,json.encode(recent),61)
lock:unlock()
if not ok then return blocked(503,'RATE_CAPACITY') end

ngx.req.read_body()
local raw=ngx.var.request_uri .. ' ' .. (ngx.req.get_body_data() or '')
local decoded=ngx.unescape_uri(ngx.unescape_uri(raw)):gsub('%+',' ')
if ngx.re.find(decoded, [[(?:\bunion\s+(?:all\s+)?select\b|\bor\s+['"]?1['"]?\s*=\s*['"]?1|\bdrop\s+table\b)]], 'ijo') then
    return blocked(403,'SQLI_SIGNATURE')
end
if ngx.re.find(decoded, [[(?:<\s*script\b|javascript\s*:|\bon(?:error|load)\s*=)]], 'ijo') then
    return blocked(403,'XSS_SIGNATURE')
end
