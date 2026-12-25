/* Export action for Lightroom Classic under Wine: opens the exported photos in the Linux version of Brush Watermark.
 *
 * Lightroom lists the programs in its "Export Actions" folder under Export > Post-Processing > After Export and starts
 * the chosen one with the exported files. This one turns the Windows paths into Linux paths and starts
 * ~/.local/bin/brush-watermark with them.
 *
 * Build: x86_64-w64-mingw32-gcc -Os -s -municode -mwindows -o lightroom-export-action.exe lightroom-export-action.c -lshell32 */
#include <windows.h>
#include <shellapi.h>
#include <stdlib.h>

typedef char *(CDECL *unix_name_func)( const WCHAR * );
typedef LONG (WINAPI *spawn_func)( char *const argv[], int wait );

static int fail( const WCHAR *text )
{
    MessageBoxW( NULL, text, L"Brush Watermark", MB_ICONERROR );
    return 1;
}

int WINAPI wWinMain( HINSTANCE inst, HINSTANCE prev, WCHAR *cmdline, int show )
{
    unix_name_func get_unix_name = (unix_name_func)GetProcAddress( GetModuleHandleW( L"kernel32" ), "wine_get_unix_file_name" );
    spawn_func spawn = (spawn_func)GetProcAddress( GetModuleHandleW( L"ntdll" ), "__wine_unix_spawnvp" );
    int argc, i, n;
    WCHAR **args = CommandLineToArgvW( GetCommandLineW(), &argc );
    char **argv;

    if (!get_unix_name || !spawn) return fail( L"This starter works only under Wine." );
    if (!args || !(argv = calloc( argc + 4, sizeof(*argv) ))) return fail( L"Not enough memory." );

    /* the shell knows the Linux home folder; the program runs on its own, so Lightroom does not wait for it */
    argv[0] = "sh";
    argv[1] = "-c";
    argv[2] = "p=$HOME/.local/bin/brush-watermark; [ -x \"$p\" ] || exit 1; setsid \"$p\" \"$@\" </dev/null >/dev/null 2>&1 &";
    argv[3] = "sh";
    for (i = 1, n = 4; i < argc; i++) if ((argv[n] = get_unix_name( args[i] ))) n++;

    if (spawn( argv, TRUE ))
        return fail( L"~/.local/bin/brush-watermark was not found.\n\nRun linux/install.sh in the Brush Watermark folder." );
    return 0;
}
