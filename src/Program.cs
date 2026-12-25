using System.Net.Sockets;
using System.Text;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

const string plugin = "local.tahoe-duo";
string socketPath = null;
string settings = null;
var times = new Dictionary<string,string>();
long instance = 0;
var input = Console.OpenStandardInput();
var output = Console.OpenStandardOutput();
while (true) {
    var header = new StringBuilder();
    while (!header.ToString().EndsWith("\r\n\r\n")) {
        int c = input.ReadByte();
        if (c < 0 || header.Length > 4096) return;
        header.Append((char)c);
    }
    if (!int.TryParse(Regex.Match(header.ToString(), @"(?i)Content-Length:\s*(\d+)").Groups[1].Value, out int size) || size is < 1 or > 8388608) return;
    var bytes = new byte[size];
    input.ReadExactly(bytes);
    var req = JsonNode.Parse(bytes);
    string method = (string)req["method"];
    if (method == "plugin/shutdown") return;
    if (req["id"] == null && method != "hook/vm.afterStart") continue;
    var response = new JsonObject { ["jsonrpc"]="2.0", ["id"]=req["id"].DeepClone() };
    try {
        var p = req["params"];
        if (method == "plugin/initialize") {
            string dir = (string)p["dataDir"];
            if ((string)p["pluginId"] != plugin || !Path.IsPathFullyQualified(dir) ||
                !Path.GetFullPath(dir).EndsWith(@"\plugins\data\" + plugin, StringComparison.OrdinalIgnoreCase)) throw new Exception("插件目录不匹配");
            socketPath = Path.GetFullPath(Path.Combine(dir, @"..\..\..\data\reims-ctl\vms\macos-tahoe\qmp.sock"));
            settings = Path.Combine(dir,"auto.json");
            response["result"] = new JsonObject { ["pluginApi"]="1.3.0", ["capabilities"]=new JsonObject() };
        } else if (method == "plugin/localeChanged") response["result"]=new JsonObject();
        else if (method is "command/invoke" or "hook/vm.afterStart" && socketPath != null) {
            bool hook = method == "hook/vm.afterStart";
            string cmd = hook ? "attach" : (string)p["command"];
            var argsNode = p["args"] as JsonObject;
            string target = (string)argsNode?["target"] ?? "both";
            if (cmd is not ("status" or "attach" or "release" or "auto") || target is not ("bt" or "wifi" or "both")) throw new Exception("未知命令或设备");
            var prefs = File.Exists(settings) ? JsonNode.Parse(File.ReadAllBytes(settings)).AsObject() : new JsonObject();
            if (cmd=="auto") {
                if(target=="both" || argsNode?["enabled"]==null) throw new Exception("请单独指定设备与开关");
                prefs[target]=(bool)argsNode["enabled"];
                Directory.CreateDirectory(Path.GetDirectoryName(settings));
                string tmp=settings+"."+Guid.NewGuid().ToString("N");
                File.WriteAllText(tmp,prefs.ToJsonString()); File.Move(tmp,settings,true);
                cmd="status";
            }
            bool bt=(bool?)prefs["bt"]??false, wifi=(bool?)prefs["wifi"]??false;
            bool skip=hook && ((string)p["vm_name"]!="macos-tahoe" || (string)p["driver_id"] is string drv && drv!="builtin.driver.reims-macos" || !(bt||wifi));
            if(hook) target=bt&&wifi?"both":bt?"bt":"wifi";
            var result=new JsonObject();
            if(!skip) {
                for(int attempt=0;;attempt++) {
                    long stamp=File.GetCreationTimeUtc(socketPath).Ticks;
                    if(instance!=stamp){times.Clear();instance=stamp;}
                    result=Run(socketPath,cmd,target,hook,times);
                    if(!hook || result["offline"]==null || attempt>=9) break;
                    Thread.Sleep(300);
                }
                result["instance"]=instance.ToString();
                result["autoBt"]=bt;result["autoWifi"]=wifi;
                if(hook) Console.Error.WriteLine("Tahoe Duo afterStart: "+result.ToJsonString());
            }
            response["result"]=result;
        } else throw new Exception("不支持此请求");
    } catch(Exception e) { response["error"] = new JsonObject { ["code"]=-32000, ["message"]=e.Message }; }
    if(req["id"]==null) continue;
    var body = Encoding.UTF8.GetBytes(response.ToJsonString());
    output.Write(Encoding.ASCII.GetBytes($"Content-Length: {body.Length}\r\n\r\n"));
    output.Write(body);
    output.Flush();
}

static JsonObject Run(string path, string command,string target,bool hook,Dictionary<string,string> times) {
    using var socket = new Socket(AddressFamily.Unix, SocketType.Stream, ProtocolType.Unspecified);
    using var timeout = new CancellationTokenSource(hook?5500:9000);
    try { socket.ConnectAsync(new UnixDomainSocketEndPoint(path),timeout.Token).AsTask().GetAwaiter().GetResult(); }
    catch (SocketException) { return new JsonObject { ["offline"]=true,["message"]="无法连接 macos-tahoe。请启动虚拟机，等系统就绪后刷新。" }; }
    using var stream = new NetworkStream(socket);
    using var reader = new StreamReader(stream, Encoding.UTF8);
    using var writer = new StreamWriter(stream, new UTF8Encoding(false)) { AutoFlush=true };
    JsonNode Read() => JsonNode.Parse(reader.ReadLineAsync(timeout.Token).AsTask().GetAwaiter().GetResult() ?? throw new IOException("QMP 已断开，请刷新确认状态"));
    if (Read()["QMP"] == null) throw new IOException("无效 QMP 响应");
    JsonNode Call(string name, JsonObject args=null) {
        writer.WriteLine(new JsonObject { ["execute"]=name, ["arguments"]=args ?? new JsonObject() }.ToJsonString());
        while(true) {
            var reply = Read();
            if (reply["event"] != null) continue;
            if (reply["error"] != null) throw new InvalidOperationException((string)reply["error"]["desc"]);
            return reply["return"] ?? throw new IOException("缺少 QMP 结果");
        }
    }
    Call("qmp_capabilities");
    if(command=="attach" && (string)Call("query-status")["status"]!="running")
        return new JsonObject{["offline"]=true,["message"]="虚拟机尚未运行，未连接"};
    var result = new JsonObject();
    string hosts = command == "release" ? "" : (string)Call("human-monitor-command", new(){["command-line"]="info usbhost"});
    foreach (var (key,vid,pid) in new[]{("bt",0x0a5c,0x21e2),("wifi",0x0bda,0x8179)}) {
        string action=target=="both"||target==key?command:"status";
        string port=key=="bt"?"6":"5";
        string id = "tahoe-duo-"+key;
        void Report(string message,bool connected=false) {
            if(!connected) times.Remove(key);
            result[key]=message;
            if(connected && times.TryGetValue(key,out string time))result[key+"Time"]=time;
        }
        JsonNode Find() => Call("qom-list", new(){["path"]="/machine/peripheral"}).AsArray().FirstOrDefault(x => (string)x["name"]==id);
        JsonNode Property(string prop) => Call("qom-get", new(){["path"]="/machine/peripheral/"+id,["property"]=prop});
        bool Attached() => (bool)Property("attached");
        void Remove() {
            Call("device_del",new(){["id"]=id});
            for(int i=0;i<10;i++) { if(Find()==null) return; Thread.Sleep(50); }
            throw new InvalidOperationException("释放尚未确认，请刷新");
        }
        try {
            var current = Find();
            if (current != null) {
                if ((string)current["type"]!="child<usb-host>" || (int)Property("vendorid")!=vid || (int)Property("productid")!=pid)
                    throw new InvalidOperationException("设备标识冲突，未操作");
                if(action=="release") { Remove(); Report("已从 QEMU 移除"); }
                else if(Attached()) Report("已挂接 · 端口 "+(string)Property("port"),true);
                else Report("路由未挂接，请先释放");
                continue;
            }
            times.Remove(key);
            if(action=="release") { Report("无本插件路由"); continue; }
            if(command=="release") { Report("未挂接"); continue; }
            int count = Regex.Matches(hosts, $@"(?im)^\s*Class [0-9a-f]+: USB device {vid:x4}:{pid:x4}\b").Count;
            if(count!=1) { result[key]=count==0?"QEMU 未发现，请检查 Windows 驱动":"存在多个同型号设备，未连接"; continue; }
            if(action=="status") { result[key]="QEMU 可见，未挂接"; continue; }
            Call("device_add",new(){["driver"]="usb-host",["bus"]="xhci.0",["port"]=port,["id"]=id,["vendorid"]=vid,["productid"]=pid});
            for(int i=0;i<14 && !Attached();i++) Thread.Sleep(150);
            if(Attached()) {times[key]=DateTimeOffset.Now.ToString("MM-dd HH:mm:ss zzz");Report("已挂接 · 端口 "+port,true);}
            else { Remove(); result[key]="未能接管，已撤销路由。检查驱动或占用"; }
        } catch (InvalidOperationException e) { result[key]=e.Message+"；请刷新核实"; }
    }
    return result;
}
