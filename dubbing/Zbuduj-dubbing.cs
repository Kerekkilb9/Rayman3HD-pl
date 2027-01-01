// Zbuduj-dubbing.exe: otwiera okno buildera (narzedzia\start.ps1) bez okna konsoli i ma własną ikonę.
// Nic poza tym nie robi. Kompiluje go "py narzedzia\r3pl.py wydanie" kompilatorem C#, który jest w każdym Windowsie.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("Rayman 3 HD - polski dubbing")]
[assembly: AssemblyProduct("Rayman 3 HD Recompiled - polska wersja")]
[assembly: AssemblyVersion("WERSJA.0")]
[assembly: AssemblyFileVersion("WERSJA.0")]

static class Program
{
    const string Tytul = "Rayman 3 HD - polski dubbing";

    static void Blad(string tekst)
    {
        MessageBox.Show(tekst, Tytul, MessageBoxButtons.OK, MessageBoxIcon.Warning);
    }

    [STAThread]
    static int Main()
    {
        Application.EnableVisualStyles();
        string start = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "narzedzia", "start.ps1");
        if (!File.Exists(start))
        {
            Blad("Najpierw rozpakuj całą paczkę do zwykłego folderu, a potem uruchom ten plik.");
            return 1;
        }
        try
        {
            ProcessStartInfo p = new ProcessStartInfo();
            p.FileName = Path.Combine(Environment.SystemDirectory, "WindowsPowerShell", "v1.0", "powershell.exe");
            p.Arguments = "-NoProfile -ExecutionPolicy Bypass -File \"" + start + "\"";
            p.UseShellExecute = false;
            p.CreateNoWindow = true;
            using (Process proces = Process.Start(p))
            {
                proces.WaitForExit();       // krótko: start.ps1 kończy się, gdy otworzy okno
                if (proces.ExitCode == 0 || proces.ExitCode == 2) return proces.ExitCode;   // 2: start.ps1 sam pokazał błąd
            }
            Blad("PowerShell nie otworzył okna. Spróbuj uruchomić narzedzia\\uruchom.cmd, tam zobaczysz komunikat.");
        }
        catch (Exception e)
        {
            Blad("Nie udało się otworzyć okna: " + e.Message + "\n\nSpróbuj uruchomić narzedzia\\uruchom.cmd.");
        }
        return 1;
    }
}
