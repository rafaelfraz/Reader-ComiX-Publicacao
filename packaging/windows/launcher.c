#define UNICODE
#define _UNICODE
#include <windows.h>
#include <wchar.h>
#include <stdlib.h>

/* Start the bundled interpreter with the application as a fixed script.
   The current directory and the user's PATH never select the interpreter. */
int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR arguments, int show) {
    wchar_t root[32768], python[32768];
    DWORD length = GetModuleFileNameW(NULL, root, ARRAYSIZE(root));
    if (!length || length >= ARRAYSIZE(root)) return 1;
    wchar_t *last = wcsrchr(root, L'\\');
    if (!last) return 1;
    *last = L'\0';
    if (swprintf(python, ARRAYSIZE(python), L"%ls\\runtime\\pythonw.exe", root) < 0) return 1;
    wchar_t *command = calloc(32768, sizeof(wchar_t));
    if (!command) return 1;
    int written = swprintf(command, 32768, L"\"%ls\" -B \"%ls\\main.py\" %ls", python, root, arguments);
    STARTUPINFOW startup = {0};
    PROCESS_INFORMATION process = {0};
    startup.cb = sizeof(startup);
    HANDLE running = CreateMutexW(NULL, FALSE, L"Local\\ReaderComiX-2-RC1-Running");
    BOOL started = written >= 0 && CreateProcessW(python, command, NULL, NULL, FALSE,
                                                  0, NULL, root, &startup, &process);
    free(command);
    if (!started) {
        MessageBoxW(NULL, L"Não foi possível iniciar o leitor. Execute o instalador novamente.",
                    L"Reader.ComiX", MB_OK | MB_ICONERROR);
        return 1;
    }
    CloseHandle(process.hThread);
    WaitForSingleObject(process.hProcess, INFINITE);
    DWORD status = 1;
    GetExitCodeProcess(process.hProcess, &status);
    CloseHandle(process.hProcess);
    if (running) CloseHandle(running);
    return (int)status;
}
