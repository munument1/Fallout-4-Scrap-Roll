// Records what one process plays and nothing else on the PC. listen.exe <process id> <seconds> <out.wav>
#include <windows.h>
#include <audioclient.h>
#include <audioclientactivationparams.h>
#include <mmdeviceapi.h>
#include <wrl/implements.h>
#include <cstdio>
#include <cstdlib>
#include <vector>
using namespace Microsoft::WRL;
struct Ready : RuntimeClass<RuntimeClassFlags<ClassicCom>, FtmBase, IActivateAudioInterfaceCompletionHandler> {
    HANDLE done = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    STDMETHOD(ActivateCompleted)(IActivateAudioInterfaceAsyncOperation*) override { SetEvent(done); return S_OK; }
};
#define TRY(x) if (HRESULT h = (x); FAILED(h)) return std::printf("%s: %08lx\n", #x, static_cast<unsigned long>(h)), 1
int main(int n, char** a) {
    if (n < 4) return 2;
    TRY(CoInitializeEx(nullptr, COINIT_MULTITHREADED));
    AUDIOCLIENT_ACTIVATION_PARAMS how{};
    how.ActivationType = AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK;
    how.ProcessLoopbackParams = {static_cast<DWORD>(std::atoi(a[1])), PROCESS_LOOPBACK_MODE_INCLUDE_TARGET_PROCESS_TREE};
    PROPVARIANT v{}; v.vt = VT_BLOB; v.blob.cbSize = sizeof how; v.blob.pBlobData = reinterpret_cast<BYTE*>(&how);
    auto ready = Make<Ready>(); ComPtr<IActivateAudioInterfaceAsyncOperation> op; HRESULT r{}; ComPtr<IUnknown> made; ComPtr<IAudioClient> client; ComPtr<IAudioCaptureClient> in;
    TRY(ActivateAudioInterfaceAsync(VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK, __uuidof(IAudioClient), &v, ready.Get(), &op));
    WaitForSingleObject(ready->done, 5000);
    TRY(op->GetActivateResult(&r, &made)); TRY(r); TRY(made.As(&client));
    WAVEFORMATEX f{WAVE_FORMAT_PCM, 2, 44100, 176400, 4, 16, 0};
    TRY(client->Initialize(AUDCLNT_SHAREMODE_SHARED, AUDCLNT_STREAMFLAGS_LOOPBACK | AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM, 2000000, 0, &f, nullptr));
    TRY(client->GetService(IID_PPV_ARGS(&in))); TRY(client->Start());
    std::vector<BYTE> all; const auto start = GetTickCount64(); const auto length = static_cast<ULONGLONG>(std::atof(a[2])*1000);
    while (GetTickCount64() - start < length) {
        Sleep(10); UINT32 size{};
        while (SUCCEEDED(in->GetNextPacketSize(&size)) && size) {
            BYTE* p{}; UINT32 frames{}; DWORD flags{};
            if (FAILED(in->GetBuffer(&p, &frames, &flags, nullptr, nullptr))) break;
            if (flags & AUDCLNT_BUFFERFLAGS_SILENT) all.insert(all.end(), frames*4, 0); else all.insert(all.end(), p, p + frames*4);
            in->ReleaseBuffer(frames);
        }
    }
    FILE* o{}; fopen_s(&o, a[3], "wb"); if (!o) return 3;
    const DWORD size = static_cast<DWORD>(all.size()), riff = size + 36, sixteen = 16;
    fwrite("RIFF", 1, 4, o); fwrite(&riff, 4, 1, o); fwrite("WAVEfmt ", 1, 8, o); fwrite(&sixteen, 4, 1, o); fwrite(&f, 16, 1, o); fwrite("data", 1, 4, o); fwrite(&size, 4, 1, o); fwrite(all.data(), 1, size, o);
    fclose(o); std::printf("%.1f s\n", size/176400.); return 0;
}
