function main() {
    var out = "";
    try {
        var dev = ipc.network().getDevice("Router-C");
        if (dev == null) {
            out = "DEVICE NOT FOUND";
        } else {
            var res = dev.enterCommand("show ip interface brief", "enable");
            out = "STATUS=" + res[0] + "\n" + res[1];
        }
    } catch (e) {
        out = "ERROR: " + e;
    }
    ipc.systemFileManager().writePlainTextToFile("E:/RIP1/pt_export_test.txt", out);
}

function cleanUp() {
}