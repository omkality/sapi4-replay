// The process lives for exactly one request. SAPI 4 engines share global state.
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

namespace Replay {
    public sealed class Request {
        public Guid Session { get; set; }
        public string Folder { get; set; }
        public string Speech { get; set; }
        public string Library { get; set; }
        public string[] Initializers { get; set; }
        public Guid ClassId { get; set; }
        public Dictionary<string, Dictionary<string, string>> Keys { get; set; }
        public Guid Mode { get; set; }
        public string[] Text { get; set; }
        public uint? Speed { get; set; }
        public ushort? Pitch { get; set; }
    }

    // Some L&H engines ask for KEY_ALL_ACCESS even when just reading the
    // voice list. Redirect only this process to a disposable tree.
    internal sealed class Settings : IDisposable {
        [DllImport("advapi32.dll")]
        static extern int RegOverridePredefKey(IntPtr root, IntPtr key);
        static readonly IntPtr Machine = new IntPtr(unchecked((int)0x80000002));
        static readonly IntPtr Classes = new IntPtr(unchecked((int)0x80000000));
        static readonly IntPtr User = new IntPtr(unchecked((int)0x80000001));
        string name;
        RegistryKey temp;

        RegistryOptions options;
        RegistryKey Create(RegistryKey parent, string path) {
            return parent.CreateSubKey(path, RegistryKeyPermissionCheck.ReadWriteSubTree, options);
        }

        public void Apply(Request request) {
            if (request.Session == Guid.Empty)
                throw new ArgumentException("Session ID required.");
            name = @"Software\Sapi4Replay_" + request.Session.ToString("N");
            // Third-party initializers create nonvolatile subkeys. Windows will
            // not allow these under a volatile key. Redirect HKCU as well.
            bool registering = request.Initializers.Length > 0;
            options = registering ? RegistryOptions.None : RegistryOptions.Volatile;
            temp = Create(Registry.CurrentUser, name);
            foreach (var item in request.Keys) {
                using (var sub = Create(temp, item.Key)) {
                    foreach (var pair in item.Value)
                        sub.SetValue(pair.Key, pair.Value, RegistryValueKind.String);
                }
            }
            foreach (var key in registering ? new[] { Machine, Classes, User } : new[] { Machine, Classes }) {
                int rc = RegOverridePredefKey(key, temp.Handle.DangerousGetHandle());
                if (rc != 0)
                    throw new Win32Exception(rc);
            }
        }

        public void Dispose() {
            if (temp == null)
                return;
            RegOverridePredefKey(User, IntPtr.Zero);
            RegOverridePredefKey(Classes, IntPtr.Zero);
            RegOverridePredefKey(Machine, IntPtr.Zero);
            temp.Dispose();
            Registry.CurrentUser.DeleteSubKeyTree(name, false);
        }
    }

    internal static class Host {
        [DllImport("kernel32.dll")]
        static extern uint SetErrorMode(uint mode);
        [DllImport("kernel32.dll")]
        static extern uint GetACP();
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool SetDefaultDllDirectories(uint flags);
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern IntPtr AddDllDirectory(string dir);
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern IntPtr LoadLibraryEx(string path, IntPtr file, uint flags);
        [DllImport("kernel32.dll", CharSet = CharSet.Ansi, ExactSpelling = true, SetLastError = true)]
        static extern IntPtr GetProcAddress(IntPtr lib, string name);
        [DllImport("user32.dll")]
        static extern uint MsgWaitForMultipleObjectsEx(uint count, IntPtr handles, uint timeout, uint mask, uint flags);

        delegate int GetFactory(ref Guid cls, ref Guid iid, out IntPtr factory);
        delegate int Make(IntPtr fac, IntPtr outer, ref Guid iid, out IntPtr obj);
        delegate int RegisterServer();

        static void Initialize(string name) {
            IntPtr library = LoadLibraryEx(Path.GetFullPath(name), IntPtr.Zero, 0x900);
            if (library == IntPtr.Zero)
                throw new Win32Exception();
            IntPtr address = GetProcAddress(library, "DllRegisterServer");
            if (address == IntPtr.Zero)
                throw new InvalidDataException("Missing initializer for " + name);
            var register = (RegisterServer)Marshal.GetDelegateForFunctionPointer(address, typeof(RegisterServer));
            int status = register();
            if (status < 0)
                throw new COMException("Initialization failed for " + name, status);
        }

        // Call IClassFactory::CreateInstance directly. The old L&H factory
        // does not support the additional queries made by the CLR wrapper.
        static T Create<T>(string dll, Guid cls) {
            IntPtr lib = LoadLibraryEx(Path.GetFullPath(dll), IntPtr.Zero, 0x900);
            if (lib == IntPtr.Zero)
                throw new Win32Exception();
            IntPtr proc = GetProcAddress(lib, "DllGetClassObject");
            if (proc == IntPtr.Zero)
                throw new Win32Exception();
            var get = (GetFactory)Marshal.GetDelegateForFunctionPointer(proc, typeof(GetFactory));
            Guid factoryId = new Guid("00000001-0000-0000-C000-000000000046");
            Guid iid = typeof(T).GUID;
            IntPtr factory, instance;
            Marshal.ThrowExceptionForHR(get(ref cls, ref factoryId, out factory));
            try {
                var slot = Marshal.ReadIntPtr(Marshal.ReadIntPtr(factory), 3 * IntPtr.Size);
                var make = (Make)Marshal.GetDelegateForFunctionPointer(slot, typeof(Make));
                Marshal.ThrowExceptionForHR(make(factory, IntPtr.Zero, ref iid, out instance));
            } finally {
                Marshal.Release(factory);
            }
            try {
                return (T)Marshal.GetObjectForIUnknown(instance);
            } finally {
                Marshal.Release(instance);
            }
        }

        static void Say(ICentral voice, Sink sink, string words, IntPtr bufferSink) {
            var data = new SData { Buffer = Marshal.StringToCoTaskMemUni(words),
                                   Size = checked((uint)(words.Length + 1) * 2) };
            try {
                sink.Started = sink.Stopped = false;
                var clock = Stopwatch.StartNew();
                voice.TextData(0, 0, data, bufferSink, typeof(IBufferSink).GUID);
                // Captain and Chatterbox send AudioStop for individual fragments.
                while (!sink.Stopped || (bufferSink != IntPtr.Zero && unchecked(Environment.TickCount - sink.LastStop) < 450)) {
                    Application.DoEvents();
                    if (clock.ElapsedMilliseconds > 45000) {
                        voice.AudioReset();
                        throw new TimeoutException("AudioStop timed out (ANSI code page " + GetACP() + ").");
                    }
                    MsgWaitForMultipleObjectsEx(0, IntPtr.Zero, 20, 0x04FF, 4);
                }
                if (!sink.Started)
                    throw new InvalidDataException("No AudioStart.");
            } finally {
                Marshal.FreeCoTaskMem(data.Buffer);
            }
        }

        static void Render(ICentral voice, IAudioFile file, Request req, string path) {
            Mode selected;
            voice.ModeGet(out selected);
            if (selected.Id != req.Mode)
                throw new InvalidDataException("SAPI returned another voice.");
            if (req.Speed.GetValueOrDefault() > 0)
                ((IAttrs)voice).SpeedSet(req.Speed.Value);
            if (req.Pitch.GetValueOrDefault() > 0)
                ((IAttrs)voice).PitchSet(req.Pitch.Value);
            bool fragmented = req.Library == "captain.dll" || req.Library == "cb.dll";
            file.RealTimeSet((ushort)(fragmented ? 1000 : 65535));
            file.Set(path, 1);
            var sink = new Sink();
            uint key;
            var ptr = Marshal.GetComInterfaceForObject(sink, typeof(ISink));
            try {
                voice.Register(ptr, typeof(ISink).GUID, out key);
            } finally {
                Marshal.Release(ptr);
            }
            IntPtr bufferSink = fragmented
                ? Marshal.GetComInterfaceForObject(new BufferSink(), typeof(IBufferSink)) : IntPtr.Zero;
            try {
                foreach (string part in req.Text)
                    Say(voice, sink, part, bufferSink);
                file.Flush();
            } finally {
                if (fragmented)
                    Marshal.Release(bufferSink);
                else
                    voice.UnRegister(key);
                GC.KeepAlive(sink);
            }
        }

        static void Run(Request req, string path) {
            if (IntPtr.Size != 4)
                throw new PlatformNotSupportedException("Build the host with /platform:x86.");
            Directory.SetCurrentDirectory(req.Folder);
            if (AddDllDirectory(req.Folder) == IntPtr.Zero || !SetDefaultDllDirectories(0xC00))
                throw new Win32Exception();
            Application.OleRequired();
            using (var keys = new Settings()) {
                IAudioFile file = null;
                ITtsEnum modes = null;
                ICentral voice = null;
                try {
                    file = Create<IAudioFile>(req.Speech, new Guid("D4623720-E4B9-11CF-8D56-00A0C9034A7E"));
                    keys.Apply(req);
                    foreach (string name in req.Initializers)
                        Initialize(name);
                    modes = Create<ITtsEnum>(req.Library, req.ClassId);
                    if (req.Mode == Guid.Empty) {
                        Mode item;
                        uint n;
                        int hr;
                        while ((hr = modes.Next(1, out item, out n)) == 0 && n > 0) {
                            Console.WriteLine("{0}\t{1}\t{2}\t{3}\t{4}\t{5}", item.Id, item.Name, item.Speaker,
                                              item.Language, item.Style, item.Engine);
                        }
                        Marshal.ThrowExceptionForHR(hr);
                        return;
                    }
                    modes.Select(req.Mode, out voice, file);
                    Render(voice, file, req, path);
                } finally {
                    if (voice != null)
                        Marshal.FinalReleaseComObject(voice);
                    if (modes != null)
                        Marshal.FinalReleaseComObject(modes);
                    if (file != null)
                        Marshal.FinalReleaseComObject(file);
                }
            }
        }

        [STAThread]
        static int Main() {
            SetErrorMode(0x8003);
            Console.InputEncoding = Console.OutputEncoding = new UTF8Encoding(false);
            string path = null;
            try {
                var req = new JavaScriptSerializer().Deserialize<Request>(Console.In.ReadToEnd());
                path = Path.Combine(Path.GetTempPath(), "sapi4-" + Guid.NewGuid().ToString("N") + ".wav");
                Run(req, path);
                if (req.Mode != Guid.Empty)
                    using (var f = File.OpenRead(path)) f.CopyTo(Console.OpenStandardOutput());
                return 0;
            } catch (Exception ex) {
                var error = Encoding.UTF8.GetBytes(String.Format("0x{0:X8} {1}", ex.HResult, ex.Message));
                Console.OpenStandardError().Write(error, 0, error.Length);
                return 1;
            } finally {
                if (path != null && File.Exists(path))
                    File.Delete(path);
            }
        }
    }
}
