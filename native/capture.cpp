// DXGI desktop duplication, per capture thread, BGRA staging readback.
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_2.h>
#include <wrl/client.h>
#include <cstring>
using Microsoft::WRL::ComPtr;
struct Capture { ComPtr<ID3D11Device> dev; ComPtr<ID3D11DeviceContext> ctx; ComPtr<IDXGIOutputDuplication> dup; ComPtr<ID3D11Texture2D> stage; UINT w=0,h=0; };
extern "C" __declspec(dllexport) void ds_close(Capture* c) { delete c; }
extern "C" __declspec(dllexport) Capture* ds_open(long left,long top,long right,long bottom) {
 ComPtr<IDXGIFactory1> factory; if(FAILED(CreateDXGIFactory1(IID_PPV_ARGS(&factory)))) return nullptr;
 for(UINT a=0;;a++){ ComPtr<IDXGIAdapter1> adapter; if(factory->EnumAdapters1(a,&adapter)!=S_OK) break;
 for(UINT o=0;;o++){ ComPtr<IDXGIOutput> output; if(adapter->EnumOutputs(o,&output)!=S_OK) break; DXGI_OUTPUT_DESC d{}; if(FAILED(output->GetDesc(&d))) continue;
 auto r=d.DesktopCoordinates; if(r.left!=left||r.top!=top||r.right!=right||r.bottom!=bottom||d.Rotation!=DXGI_MODE_ROTATION_IDENTITY) continue;
 auto c=new Capture; ComPtr<IDXGIOutput1> out; if(FAILED(output.As(&out))||FAILED(D3D11CreateDevice(adapter.Get(),D3D_DRIVER_TYPE_UNKNOWN,nullptr,D3D11_CREATE_DEVICE_BGRA_SUPPORT,nullptr,0,D3D11_SDK_VERSION,&c->dev,nullptr,&c->ctx))||FAILED(out->DuplicateOutput(c->dev.Get(),&c->dup))){delete c; return nullptr;}
 c->w=right-left;c->h=bottom-top;return c;
 }} return nullptr;
}
extern "C" __declspec(dllexport) int ds_read(Capture* c,unsigned char* dst,size_t size){
 if(!c||!dst||size<size_t(c->w)*c->h*4)return -1;
 DXGI_OUTDUPL_FRAME_INFO info{}; ComPtr<IDXGIResource> resource; auto hr=c->dup->AcquireNextFrame(16,&info,&resource); if(hr==DXGI_ERROR_WAIT_TIMEOUT)return 0; if(FAILED(hr))return -1;
 int result=-1; ComPtr<ID3D11Texture2D> tex;
 if(SUCCEEDED(resource.As(&tex))){ D3D11_TEXTURE2D_DESC d{};tex->GetDesc(&d);
 if(d.Width==c->w&&d.Height==c->h&&d.Format==DXGI_FORMAT_B8G8R8A8_UNORM){
 if(!c->stage){d.Usage=D3D11_USAGE_STAGING;d.BindFlags=0;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;d.MiscFlags=0;c->dev->CreateTexture2D(&d,nullptr,&c->stage);}
 if(c->stage){c->ctx->CopyResource(c->stage.Get(),tex.Get());D3D11_MAPPED_SUBRESOURCE m{};if(SUCCEEDED(c->ctx->Map(c->stage.Get(),0,D3D11_MAP_READ,0,&m))){for(UINT y=0;y<c->h;y++)std::memcpy(dst+size_t(y)*c->w*4,static_cast<unsigned char*>(m.pData)+size_t(y)*m.RowPitch,size_t(c->w)*4);c->ctx->Unmap(c->stage.Get(),0);result=1;}}
 }} c->dup->ReleaseFrame();return result;
}
