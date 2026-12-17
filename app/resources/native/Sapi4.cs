using System;
using System.Runtime.InteropServices;

// SAPI 4 SDK: keep native vtable order, including unused methods.
namespace Replay {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    public struct Mode {
        public Guid Engine;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 262)]
        public string Mfg;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 262)]
        public string Product;
        public Guid Id;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 262)]
        public string Name;
        public ushort Language;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 64)]
        public string Dialect;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 262)]
        public string Speaker;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 262)]
        public string Style;
        public ushort Gender, Age;
        public uint Features, Interfaces, EngineFeatures;
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct SData {
        public IntPtr Buffer;
        public uint Size;
    }

    [ComImport, Guid("6B837B20-4A47-101B-931A-00AA0047BA4F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface ITtsEnum {
        [PreserveSig]
        int Next(uint n, out Mode info, out uint fetched);
        void Skip(uint n);
        void Reset();
        void Clone(out ITtsEnum c);
        void Select(Guid id, out ICentral central, [MarshalAs(UnmanagedType.IUnknown)] object audio);
    }

    [ComImport, Guid("FD7C2320-3D6D-11B9-C000-FED6CBA3B1A9"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IAudioFile {
        void Register(IntPtr sink);
        void Set([MarshalAs(UnmanagedType.LPWStr)] string file, uint id);
        void Add([MarshalAs(UnmanagedType.LPWStr)] string file, uint id);
        void Flush();
        void RealTimeSet(ushort t);
        void RealTimeGet(out ushort t);
    }

    [ComImport, Guid("28016060-4A47-101B-931A-00AA0047BA4F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface ICentral {
        void Inject(IntPtr data);
        void ModeGet(out Mode info);
        void Phoneme(int set, uint flags, SData data, IntPtr output);
        void PosnGet(out ulong p);
        void TextData(int set, uint flags, SData data, IntPtr sink, Guid iid);
        void ToFileTime(IntPtr p, IntPtr time);
        void AudioPause();
        void AudioResume();
        void AudioReset();
        void Register(IntPtr sink, Guid iid, out uint key);
        void UnRegister(uint key);
    }

    [ComImport, Guid("1287A280-4A47-101B-931A-00AA0047BA4F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IAttrs {
        void PitchGet(out ushort pitch);
        void PitchSet(ushort pitch);
        void RealTimeGet(out uint val);
        void RealTimeSet(uint val);
        void SpeedGet(out uint speed);
        void SpeedSet(uint speed);
        void VolumeGet(out uint vol);
        void VolumeSet(uint vol);
    }

    [ComVisible(true), Guid("C0FA8F40-4A46-101B-931A-00AA0047BA4F"),
     InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface ISink {
        void AttribChanged(uint a);
        void AudioStart(ulong p);
        void AudioStop(ulong p);
        void Visual(ulong p, ushort ipa, ushort engine, uint hints, IntPtr mouth);
    }

    [ComVisible(true), ClassInterface(ClassInterfaceType.None)]
    public sealed class Sink : ISink {
        public volatile bool Started, Stopped;
        public volatile int LastStop;
        public void AttribChanged(uint a) {}
        public void AudioStart(ulong p) {
            Started = true;
            Stopped = false;
        }
        public void AudioStop(ulong p) {
            LastStop = Environment.TickCount;
            Stopped = true;
        }
        public void Visual(ulong p, ushort ipa, ushort engine, uint hints, IntPtr mouth) {}
    }

    [ComVisible(true), Guid("E4963D40-C743-11cd-80E5-00AA003E4B50"),
     InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IBufferSink {
        void Done(ulong position, uint flags);
        void Started(ulong position);
        void Bookmark(ulong position, uint id);
        void WordPosition(ulong position, uint offset);
    }

    [ComVisible(true), ClassInterface(ClassInterfaceType.None)]
    public sealed class BufferSink : IBufferSink {
        public void Done(ulong position, uint flags) {}
        public void Started(ulong position) {}
        public void Bookmark(ulong position, uint id) {}
        public void WordPosition(ulong position, uint offset) {}
    }
}
