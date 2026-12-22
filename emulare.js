// ===== Colector PT -> CSV (numai comenzi show) =====
var ROUTERS     = ["Router-A", "Router-B", "Router-C", "Router-D"];
var DATA_DIR    = "E:/RIP1/data/";
var LABEL_FILE  = "E:/RIP1/label.txt";
var STATUS_FILE = "E:/RIP1/collector_status.txt";
var INTERVAL_MS = 15000;   // pauza dintre cicluri (timp real)
var FLUSH_EVERY = 4;       // scrie fisierele la fiecare 4 cicluri

var HDR_IF  = "run,cycle,real_ms,uptime_s,router,iface,link,proto,in_pkts,in_bytes,out_pkts,out_bytes,in_err,out_err,in_drops,out_drops,multicast,broadcasts,resets,label";
var HDR_ACL = "run,cycle,real_ms,uptime_s,router,acl,seq,action,matches,rule,label";
var HDR_SUM = "run,cycle,real_ms,uptime_s,router,ospf_neighbors,ospf_full,collect_ms,label";

var fm = null;
var timer = null;
var runId = "";
var cycle = 0;
var chunk = 0;
var rowsIf = [];
var rowsAcl = [];
var rowsSum = [];
var lastError = "";

function pad(n, w) {
    var s = String(n);
    while (s.length < w) { s = "0" + s; }
    return s;
}

function csv(a) {
    var o = [];
    for (var i = 0; i < a.length; i++) { o.push(String(a[i]).replace(/,/g, " ")); }
    return o.join(",");
}

function num(re, text) {
    var m = text.match(re);
    return m ? m[1] : "";
}

// Privilegiu minim: singurele comenzi permise sunt cele "show"
function show(dev, cmd) {
    if (cmd.indexOf("show ") !== 0) { throw "Doar comenzi show: " + cmd; }
    var r = dev.enterCommand(cmd, "enable");
    return String(r.second);
}

function readLabel() {
    try {
        if (fm.fileExists(LABEL_FILE)) {
            var s = String(fm.getFileContents(LABEL_FILE)).replace(/\s+/g, "");
            if (s !== "") { return s; }
        }
    } catch (e) { lastError = "label: " + e; }
    return "unlabeled";
}

function parseUptime(s) {
    var t = 0, m;
    m = s.match(/(\d+) year/);   if (m) { t += m[1] * 31536000; }
    m = s.match(/(\d+) week/);   if (m) { t += m[1] * 604800; }
    m = s.match(/(\d+) day/);    if (m) { t += m[1] * 86400; }
    m = s.match(/(\d+) hour/);   if (m) { t += m[1] * 3600; }
    m = s.match(/(\d+) minute/); if (m) { t += m[1] * 60; }
    m = s.match(/(\d+) second/); if (m) { t += Number(m[1]); }
    return t;
}

function parseInterfaces(text) {
    var out = [], cur = null;
    var lines = text.split("\n");
    for (var i = 0; i < lines.length; i++) {
        var line = lines[i].replace(/\r/g, "");
        var h = line.match(/^(\S+) is ([^,]+), line protocol is (\S+)/);
        if (h) {
            if (cur) { out.push(cur); }
            cur = { name: h[1], link: h[2], proto: h[3], body: "" };
        } else if (cur) {
            cur.body += line + "\n";
        }
    }
    if (cur) { out.push(cur); }
    return out;
}

function parseOspf(text) {
    var n = 0, full = 0;
    var lines = text.split("\n");
    for (var i = 0; i < lines.length; i++) {
        var m = lines[i].match(/^\s*(\d+\.\d+\.\d+\.\d+)\s+\d+\s+(\S+)/);
        if (m) { n++; if (m[2].indexOf("FULL") === 0) { full++; } }
    }
    return [n, full];
}

function parseAcl(text) {
    var out = [], name = "";
    var lines = text.split("\n");
    for (var i = 0; i < lines.length; i++) {
        var l = lines[i].replace(/\r/g, "");
        var h = l.match(/^(?:Standard|Extended) IP access list (\S+)/);
        if (h) { name = h[1]; continue; }
        var m = l.match(/^\s+(\d+)\s+(permit|deny)\s+(.*)$/);
        if (m && name !== "") {
            var rest = m[3], mc = "0";
            var c = rest.match(/\((\d+) match\(es\)\)\s*$/);
            if (c) {
                mc = c[1];
                rest = rest.replace(/\s*\(\d+ match\(es\)\)\s*$/, "");
            }
            out.push({ acl: name, seq: m[1], action: m[2], matches: mc, rule: rest });
        }
    }
    return out;
}

function collectRouter(name, label, realMs) {
    var dev = ipc.network().getDevice(name);
    if (dev == null) { lastError = "lipseste pe canvas: " + name; return; }
    var t0 = new Date().getTime();

    var vt = show(dev, "show version | include uptime is");
    var um = vt.match(/uptime is ([^\r\n]*)/);
    if (!um) {
        vt = show(dev, "show version");
        um = vt.match(/uptime is ([^\r\n]*)/);
    }
    var upS = um ? parseUptime(um[1]) : "";

    var ifs = parseInterfaces(show(dev, "show interfaces"));
    for (var i = 0; i < ifs.length; i++) {
        var p = ifs[i], b = p.body;
        var pin = b.match(/(\d+) packets input, (\d+) bytes/);
        var pout = b.match(/(\d+) packets output, (\d+) bytes/);
        rowsIf.push(csv([runId, cycle, realMs, upS, name, p.name, p.link, p.proto,
            pin ? pin[1] : "", pin ? pin[2] : "",
            pout ? pout[1] : "", pout ? pout[2] : "",
            num(/(\d+) input errors/, b), num(/(\d+) output errors/, b),
            num(/Input queue: \d+\/\d+\/(\d+)/, b), num(/Total output drops: (\d+)/, b),
            num(/(\d+) multicast,/, b), num(/Received (\d+) broadcasts/, b),
            num(/(\d+) interface resets/, b), label]));
    }

    var acl = parseAcl(show(dev, "show access-lists"));
    for (var j = 0; j < acl.length; j++) {
        var r = acl[j];
        rowsAcl.push(csv([runId, cycle, realMs, upS, name, r.acl, r.seq, r.action, r.matches, r.rule, label]));
    }

    var os = parseOspf(show(dev, "show ip ospf neighbor"));
    rowsSum.push(csv([runId, cycle, realMs, upS, name, os[0], os[1],
        new Date().getTime() - t0, label]));
}

function flush() {
    if (rowsSum.length === 0) { return; }
    var tag = pad(chunk + 1, 4) + ".csv";
    var base = DATA_DIR + runId + "_";
    var ok1 = fm.writePlainTextToFile(base + "if_" + tag, HDR_IF + "\n" + rowsIf.join("\n"));
    var ok2 = fm.writePlainTextToFile(base + "acl_" + tag, HDR_ACL + "\n" + rowsAcl.join("\n"));
    var ok3 = fm.writePlainTextToFile(base + "sum_" + tag, HDR_SUM + "\n" + rowsSum.join("\n"));
    if (ok1 && ok2 && ok3) {
        chunk++;
        rowsIf = []; rowsAcl = []; rowsSum = [];
    } else {
        lastError = "scriere esuata (exista folderul " + DATA_DIR + " ?)";
    }
}

function status(label) {
    fm.writePlainTextToFile(STATUS_FILE,
        "run=" + runId +
        "\ncycle=" + cycle +
        "\nchunks_written=" + chunk +
        "\nlabel=" + label +
        "\nbuffered_rows=" + rowsIf.length +
        "\nlast_error=" + lastError +
        "\nupdated=" + new Date().toString());
}

function doCycle() {
    cycle++;
    var realMs = new Date().getTime();
    var label = readLabel();
    for (var i = 0; i < ROUTERS.length; i++) {
        try { collectRouter(ROUTERS[i], label, realMs); }
        catch (e) { lastError = ROUTERS[i] + ": " + e; }
    }
    if (cycle % FLUSH_EVERY === 0) { flush(); }
    status(label);
}

function loop() {
    try { doCycle(); } catch (e) { lastError = "ciclu: " + e; }
    timer = setTimeout(loop, INTERVAL_MS);
}

function main() {
    fm = ipc.systemFileManager();
    var d = new Date();
    runId = "run_" + d.getFullYear() + pad(d.getMonth() + 1, 2) + pad(d.getDate(), 2) +
            "_" + pad(d.getHours(), 2) + pad(d.getMinutes(), 2) + pad(d.getSeconds(), 2);
    try { dprint("colector pornit: " + runId); } catch (e) {}
    loop();
}

function cleanUp() {
    if (timer !== null) { clearTimeout(timer); timer = null; }
    try { flush(); } catch (e) {}
}