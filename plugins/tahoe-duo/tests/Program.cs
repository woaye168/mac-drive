using System.Diagnostics;
using System.Net.Sockets;
using System.Text;
using System.Text.Json.Nodes;
using System.Text.Json;
var root=Path.GetFullPath("test-"+Guid.NewGuid().ToString("N")[..6]);
var dir=Directory.CreateDirectory(root+@"\data\reims-ctl\vms\macos-tahoe");
var sock=dir.FullName+@"\qmp.sock";
using var plugin=Process.Start(new ProcessStartInfo(@"stage020\Duo.exe"){RedirectStandardInput=true,RedirectStandardOutput=true,UseShellExecute=false});
var input=plugin.StandardInput.BaseStream;
var output=plugin.StandardOutput.BaseStream;
JsonNode Rpc(string method,object p){
 var body=JsonSerializer.SerializeToUtf8Bytes(new {jsonrpc="2.0",id=1,method,@params=p});
 input.Write(Encoding.ASCII.GetBytes($"Content-Length: {body.Length}\r\n\r\n"));input.Write(body);input.Flush();
 string h="";
 while(!h.EndsWith("\r\n\r\n")){int c=output.ReadByte();if(c<0)throw new Exception("EOF");h+=(char)c;}
 var payload=new byte[int.Parse(h.Split(':')[1])];output.ReadExactly(payload);
  var r=JsonNode.Parse(payload);return r["result"]??throw new Exception(r.ToJsonString());
}
void Check(bool ok){if(!ok)throw new Exception("check failed");}
Rpc("plugin/initialize",new {pluginId="local.tahoe-duo",dataDir=root+@"\plugins\data\local.tahoe-duo"});
JsonNode Run(string command)=>Rpc("command/invoke",new{command});
Check(Run("status")["message"]!=null);
if(args.Length>0){
 using var q=Process.Start(new ProcessStartInfo(args[0]){ArgumentList={"-machine","q35,accel=tcg","-nodefaults","-display","none","-S","-device","qemu-xhci,id=xhci","-qmp",$"unix:{sock},server=on,wait=off"}});
 try{for(int i=0;i<100&&!File.Exists(sock)&&!q.HasExited;i++)Thread.Sleep(40);Check(Run("status")["wifi"]!=null);}
 finally{if(!q.HasExited)q.Kill();q.WaitForExit();}
}
else {
 using var listener=new Socket(AddressFamily.Unix,SocketType.Stream,ProtocolType.Unspecified);
 listener.Bind(new UnixDomainSocketEndPoint(sock)); listener.Listen(2);
 var devices=new Dictionary<string,JsonNode>();int added=0;
 var server=Task.Run(()=>{
 for(int i=0;i<14;i++){
 using var client=listener.Accept();using var stream=new NetworkStream(client);using var reader=new StreamReader(stream);using var writer=new StreamWriter(stream,new UTF8Encoding(false)){AutoFlush=true};
 writer.WriteLine("{\"QMP\":{}}");
 while(reader.ReadLine() is string line){
 var cmd=JsonNode.Parse(line);var a=cmd["arguments"];string id=(string)a["id"];object r=new{};
 switch((string)cmd["execute"]){
  case "qmp_capabilities":break;
  case "query-status":r=new{status="running"};break;
 case "human-monitor-command":r="Class 00: USB device 0a5c:4502\r\nClass 00: USB device 0bda:8179\r\nClass 00: USB device 0a5c:21e2\r\n"+(i==4?"Class 00: USB device 0bda:8179":"");break;
 case "qom-list":r=devices.Keys.Select(name=>new{name,type="child<usb-host>"}).ToArray();break;
  case "device_add":Check(id is "tahoe-duo-bt" or "tahoe-duo-wifi");Check((string)a["port"]==(id.EndsWith("bt")?"6":"5")&&(string)a["bus"]=="xhci.0");devices.Add(id,a);added++;break;
 case "device_del":Check(devices.Remove(id));break;
 case "qom-get":var prop=(string)a["property"];r=prop=="attached"?i!=5:devices[((string)a["path"]).Split('/').Last()][prop];break;
 default:throw new Exception(line);
 }
 writer.WriteLine(JsonSerializer.Serialize(new{@return=r}));
 }
 }
 });
 Run("status");Run("attach");Run("attach");Check(added==2&&devices.Count==2);Run("release");Check(devices.Count==0);
 Check(((string)Run("status")["wifi"]).Contains("多个"));Run("attach");Check(devices.Count==0&&added==4);
 JsonNode Hook(string vm="macos-tahoe")=>Rpc("hook/vm.afterStart",new{vm_name=vm,driver_id="builtin.driver.reims-macos",pid=123});
 JsonNode Single(string command,string target)=>Rpc("command/invoke",new{command,args=new{target,enabled=true}});
 Check(Hook().AsObject().Count==0);
 Check((bool)Single("auto","bt")["autoBt"]);
 Check(Hook("other").AsObject().Count==0);
 Check(Hook()["btTime"]!=null&&devices.Count==1&&devices.ContainsKey("tahoe-duo-bt"));
 Single("attach","wifi"); Check(devices.Count==2);
 Single("release","bt"); Check(devices.Count==1&&devices.ContainsKey("tahoe-duo-wifi"));
 Single("auto","wifi");Run("release");Check(devices.Count==0);
 Hook();Check(devices.Count==2);Run("release");server.Wait();Check(devices.Count==0);
}
input.Close();plugin.WaitForExit(2000);Console.WriteLine("PASS");
