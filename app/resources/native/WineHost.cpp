// Win32 SAPI 4 ABI for the headless Wine worker. Compiled with i686-w64-mingw32-g++.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <ole2.h>
#include <stdio.h>
#include <string>
#include <vector>

using std::wstring;

struct Mode
{
    GUID engine;
    WCHAR manufacturer[262], product[262];
    GUID id;
    WCHAR name[262];
    WORD language;
    WCHAR dialect[64], speaker[262], style[262];
    WORD gender, age;
    DWORD features, interfaces, flags;
};
struct Data
{
    void *p;
    DWORD length;
};

// Unused slots preserve the layout of the original COM interfaces.
struct Audio : IUnknown
{
    STDMETHOD(Register)(void *) PURE;
    STDMETHOD(Set)(LPCWSTR, DWORD) PURE;
    STDMETHOD(Add)(LPCWSTR, DWORD) PURE;
    STDMETHOD(Flush)() PURE;
    STDMETHOD(RealTimeSet)(WORD) PURE;
};
struct Central : IUnknown
{
    STDMETHOD(Inject)(LPCWSTR) PURE;
    STDMETHOD(ModeGet)(Mode *) PURE;
    STDMETHOD(Phoneme)(int, DWORD, Data, Data *) PURE;
    STDMETHOD(PosnGet)(ULONGLONG *) PURE;
    STDMETHOD(TextData)(int, DWORD, Data, void *, IID) PURE;
    STDMETHOD(ToFileTime)(ULONGLONG *, FILETIME *) PURE;
    STDMETHOD(AudioPause)() PURE;
    STDMETHOD(AudioResume)() PURE;
    STDMETHOD(AudioReset)() PURE;
    STDMETHOD(Register)(void *, IID, DWORD *) PURE;
    STDMETHOD(UnRegister)(DWORD) PURE;
};
struct Modes : IUnknown
{
    STDMETHOD(Next)(ULONG, Mode *, ULONG *) PURE;
    STDMETHOD(Skip)(ULONG) PURE;
    STDMETHOD(Reset)() PURE;
    STDMETHOD(Clone)(Modes **) PURE;
    STDMETHOD(Select)(GUID, Central **, IUnknown *) PURE;
};
struct Attributes : IUnknown
{
    STDMETHOD(PitchGet)(WORD *) PURE;
    STDMETHOD(PitchSet)(WORD) PURE;
    STDMETHOD(RealTimeGet)(DWORD *) PURE;
    STDMETHOD(RealTimeSet)(DWORD) PURE;
    STDMETHOD(SpeedGet)(DWORD *) PURE;
    STDMETHOD(SpeedSet)(DWORD) PURE;
};

static void check(HRESULT hr, const char *what)
{
    if (FAILED(hr))
    {
        fprintf(stderr, "%s (0x%08lx)\n", what, (unsigned long)hr);
        exit(1);
    }
}
#define CHECK(call) check((call), #call)

static GUID guid(const wstring &s)
{
    GUID g{};
    if (!s.empty())
        CHECK(CLSIDFromString((L"{" + s + L"}").c_str(), &g));
    return g;
}

static std::string utf8(const wstring &s)
{
    int len = WideCharToMultiByte(CP_UTF8, 0, s.c_str(), -1, nullptr, 0, nullptr, nullptr);
    std::string out(len, '\0');
    WideCharToMultiByte(CP_UTF8, 0, s.c_str(), -1, &out[0], len, nullptr, nullptr);
    out.resize(len - 1);
    return out;
}

static std::string id(GUID g)
{
    wchar_t text[40];
    StringFromGUID2(g, text, 40);
    return utf8(text).substr(1, 36);
}

static const GUID notify = guid(L"c0fa8f40-4a46-101b-931a-00aa0047ba4f");
struct Sink : IUnknown
{
    volatile bool stopped = false;
    volatile DWORD lastStop = 0;
    STDMETHOD(QueryInterface)(REFIID iid, void **out) override
    {
        if (iid != IID_IUnknown && iid != notify)
        {
            *out = nullptr;
            return E_NOINTERFACE;
        }
        *out = this;
        return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override
    {
        return 1;
    }
    ULONG STDMETHODCALLTYPE Release() override
    {
        return 1;
    }
    STDMETHOD(AttribChanged)(DWORD)
    {
        return S_OK;
    }
    STDMETHOD(AudioStart)(ULONGLONG)
    {
        stopped = false;
        return S_OK;
    }
    STDMETHOD(AudioStop)(ULONGLONG)
    {
        lastStop = GetTickCount();
        stopped = true;
        return S_OK;
    }
    STDMETHOD(Visual)(ULONGLONG, WCHAR, WCHAR, DWORD, void *)
    {
        return S_OK;
    }
};

static HMODULE load(const wstring &name)
{
    HMODULE mod = LoadLibraryW(name.c_str());
    if (!mod)
        check(HRESULT_FROM_WIN32(GetLastError()), utf8(name).c_str());
    return mod;
}

template <class T> T *create(const wstring &dll, GUID clsid, GUID iid)
{
    using Factory = HRESULT(WINAPI *)(REFCLSID, REFIID, void **);
    auto factory = (Factory)GetProcAddress(load(dll), "DllGetClassObject");
    if (!factory)
        check(E_NOINTERFACE, "DllGetClassObject");
    IClassFactory *f = nullptr;
    T *obj = nullptr;
    CHECK(factory(clsid, IID_IClassFactory, (void **)&f));
    CHECK(f->CreateInstance(nullptr, iid, (void **)&obj));
    f->Release();
    return obj;
}

// All input from Python consists of NUL-terminated UTF-16LE fields.
static wstring field(FILE *in)
{
    wstring value;
    wchar_t c;
    while (fread(&c, sizeof(c), 1, in) == 1)
    {
        if (!c)
            return value;
        value += c;
    }
    check(E_INVALIDARG, "Incomplete request");
    return {};
}

static HKEY configure(FILE *in, const wstring &session)
{
    HKEY root;
    LONG rc =
        RegCreateKeyExW(HKEY_CURRENT_USER, session.c_str(), 0, nullptr, 0, KEY_ALL_ACCESS, nullptr, &root, nullptr);
    CHECK(HRESULT_FROM_WIN32(rc));
    for (;;)
    {
        auto path = field(in);
        if (path.empty())
            break;
        auto name = field(in);
        auto value = field(in);
        HKEY key;
        CHECK(HRESULT_FROM_WIN32(
            RegCreateKeyExW(root, path.c_str(), 0, nullptr, 0, KEY_ALL_ACCESS, nullptr, &key, nullptr)));
        CHECK(HRESULT_FROM_WIN32(
            RegSetValueExW(key, name.c_str(), 0, REG_SZ, (const BYTE *)value.c_str(), (value.size() + 1) * 2)));
        RegCloseKey(key);
    }
    CHECK(HRESULT_FROM_WIN32(RegOverridePredefKey(HKEY_LOCAL_MACHINE, root)));
    CHECK(HRESULT_FROM_WIN32(RegOverridePredefKey(HKEY_CLASSES_ROOT, root)));
    return root;
}

static const GUID bufferNotify = guid(L"e4963d40-c743-11cd-80e5-00aa003e4b50");
struct Buffer : IUnknown
{
    STDMETHOD(QueryInterface)(REFIID iid, void **out) override
    {
        if (iid != IID_IUnknown && iid != bufferNotify)
        {
            *out = nullptr;
            return E_NOINTERFACE;
        }
        *out = this;
        return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override
    {
        return 1;
    }
    ULONG STDMETHODCALLTYPE Release() override
    {
        return 1;
    }
    STDMETHOD(Done)(ULONGLONG, DWORD)
    {
        return S_OK;
    }
    STDMETHOD(Started)(ULONGLONG)
    {
        return S_OK;
    }
    STDMETHOD(Bookmark)(ULONGLONG, DWORD)
    {
        return S_OK;
    }
    STDMETHOD(Position)(ULONGLONG, DWORD)
    {
        return S_OK;
    }
};

static void speak(Central *voice, Sink &sink, wstring &text, Buffer *buffer)
{
    sink.stopped = false;
    Data data{&text[0], DWORD((text.size() + 1) * 2)};
    CHECK(voice->TextData(0, 0, data, buffer, bufferNotify));
    DWORD start = GetTickCount();
    // Captain and Chatterbox send AudioStop for individual fragments.
    // Pump messages until the final stop has been quiet for a short interval.
    auto pending = [&]() { return !sink.stopped || (buffer && GetTickCount() - sink.lastStop < 450); };
    while (pending())
    {
        MSG msg;
        while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE))
        {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
        if (GetTickCount() - start > 45000)
            check(E_ABORT, "AudioStop timed out");
        if (pending())
            MsgWaitForMultipleObjectsEx(0, nullptr, 20, QS_ALLINPUT, MWMO_INPUTAVAILABLE);
    }
}

int wmain(int argc, wchar_t **argv)
{
    if (argc != 2 || !GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "wine_get_version"))
        return 2;
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX);
    auto in = _wfopen(argv[1], L"rb");
    if (!in)
        return 3;
    auto folder = field(in);
    auto speech = field(in);
    auto library = field(in);
    GUID cls = guid(field(in)), mode = guid(field(in));
    auto dest = field(in);
    auto speed = _wtoi(field(in).c_str()), pitch = _wtoi(field(in).c_str());
    if (!SetCurrentDirectoryW(folder.c_str()) || !SetDllDirectoryW(folder.c_str()))
        return 4;
    CHECK(OleInitialize(nullptr));
    auto audio = create<Audio>(speech, guid(L"d4623720-e4b9-11cf-8d56-00a0c9034a7e"),
                               guid(L"fd7c2320-3d6d-11b9-c000-fed6cba3b1a9"));
    wstring session = L"Software\\Replay" + field(in);
    auto root = configure(in, session);
    // IBM's dictionaries build their own tables. The keys exist only inside
    // this request's redirected registry in the container's temporary prefix.
    for (;;)
    {
        auto module = field(in);
        if (module.empty())
            break;
        using Register = HRESULT(WINAPI *)();
        auto initialize = (Register)GetProcAddress(load(module), "DllRegisterServer");
        if (!initialize)
            check(E_NOINTERFACE, "Missing language initializer");
        check(initialize(), utf8(module).c_str());
    }
    auto voices = create<Modes>(library, cls, guid(L"6b837b20-4a47-101b-931a-00aa0047ba4f"));
    if (mode == GUID_NULL)
    {
        Mode item{};
        ULONG n = 0;
        HRESULT hr;
        while ((hr = voices->Next(1, &item, &n)) == S_OK && n)
            printf("%s\t%s\t%s\t%d\t%s\t%s\n", id(item.id).c_str(), utf8(item.name).c_str(), utf8(item.speaker).c_str(),
                   item.language, utf8(item.style).c_str(), id(item.engine).c_str());
        CHECK(hr);
    }
    else
    {
        Central *voice = nullptr;
        CHECK(voices->Select(mode, &voice, audio));
        Mode item{};
        CHECK(voice->ModeGet(&item));
        if (item.id != mode)
            check(E_FAIL, "Unexpected SAPI mode");
        if (speed || pitch)
        {
            Attributes *attrs = nullptr;
            CHECK(voice->QueryInterface(guid(L"1287a280-4a47-101b-931a-00aa0047ba4f"), (void **)&attrs));
            if (speed)
                CHECK(attrs->SpeedSet(speed));
            if (pitch)
                CHECK(attrs->PitchSet(pitch));
            attrs->Release();
        }
        bool fragmented = library == L"captain.dll" || library == L"cb.dll";
        CHECK(audio->RealTimeSet(fragmented ? 1000 : 65535));
        CHECK(audio->Set(dest.c_str(), 1));
        Sink sink;
        Buffer buffer;
        DWORD key;
        CHECK(voice->Register(&sink, notify, &key));
        for (;;)
        {
            auto text = field(in);
            if (text.empty())
                break;
            speak(voice, sink, text, fragmented ? &buffer : nullptr);
        }
        CHECK(audio->Flush());
        // These two engines crash in UnRegister. Release them while both
        // stack-allocated notification sinks are still alive.
        if (!fragmented)
            voice->UnRegister(key);
        voice->Release();
    }
    voices->Release();
    audio->Release();
    RegOverridePredefKey(HKEY_CLASSES_ROOT, nullptr);
    RegOverridePredefKey(HKEY_LOCAL_MACHINE, nullptr);
    RegCloseKey(root);
    RegDeleteTreeW(HKEY_CURRENT_USER, session.c_str());
    fclose(in);
    OleUninitialize();
    return 0;
}
