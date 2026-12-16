/* QuetGiaIPhone.exe – trình chạy portable: mở runtime\pythonw.exe runtime\app\app.py (không hiện cửa sổ đen). */
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <windows.h>
#include <wchar.h>

static void prepend_path(const wchar_t *dir) {
    wchar_t old[32767]; DWORD n = GetEnvironmentVariableW(L"PATH", old, 32767);
    static wchar_t buf[40000];
    if (n == 0 || n >= 32767) old[0] = 0;
    swprintf(buf, 40000, L"%ls;%ls", dir, old);
    SetEnvironmentVariableW(L"PATH", buf);
}

int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, LPWSTR cmdline, int show) {
    wchar_t exe[MAX_PATH], dir[MAX_PATH], py[MAX_PATH], app[MAX_PATH], tmp[MAX_PATH];
    GetModuleFileNameW(NULL, exe, MAX_PATH);
    wcscpy(dir, exe);
    wchar_t *s = wcsrchr(dir, L'\\'); if (s) *s = 0;

    swprintf(py, MAX_PATH, L"%ls\\runtime\\pythonw.exe", dir);
    swprintf(app, MAX_PATH, L"%ls\\runtime\\app\\app.py", dir);
    if (GetFileAttributesW(py) == INVALID_FILE_ATTRIBUTES || GetFileAttributesW(app) == INVALID_FILE_ATTRIBUTES) {
        MessageBoxW(NULL, L"Thiếu thư mục 'runtime' cạnh QuetGiaIPhone.exe.\nHãy giải nén đầy đủ file zip rồi chạy lại.",
                    L"Quét Giá iPhone", MB_ICONERROR);
        return 1;
    }
    SetEnvironmentVariableW(L"QGI_HOME", dir);
    SetEnvironmentVariableW(L"QGI_EXE", exe);
    SetEnvironmentVariableW(L"PYTHONNOUSERSITE", L"1");
    SetEnvironmentVariableW(L"PYTHONHOME", NULL);
    SetEnvironmentVariableW(L"PYTHONPATH", NULL);
    SetEnvironmentVariableW(L"PYTHONUTF8", L"1");
    swprintf(tmp, MAX_PATH, L"%ls\\runtime\\Library\\bin", dir); prepend_path(tmp);
    swprintf(tmp, MAX_PATH, L"%ls\\runtime", dir); prepend_path(tmp);

    static wchar_t cmd[8192];
    swprintf(cmd, 8192, L"\"%ls\" \"%ls\" %ls", py, app, cmdline ? cmdline : L"");
    STARTUPINFOW si; PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof si); si.cb = sizeof si;
    ZeroMemory(&pi, sizeof pi);
    if (!CreateProcessW(py, cmd, NULL, NULL, FALSE, 0, NULL, dir, &si, &pi)) {
        wchar_t msg[512]; swprintf(msg, 512, L"Không chạy được Python (mã lỗi %lu).", GetLastError());
        MessageBoxW(NULL, msg, L"Quét Giá iPhone", MB_ICONERROR);
        return 1;
    }
    /* Lịch Windows (--auto): chờ quét xong để Task Scheduler biết kết quả */
    if (cmdline && wcsstr(cmdline, L"--auto")) WaitForSingleObject(pi.hProcess, INFINITE);
    CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
    return 0;
}
