using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Windows.Forms;
class Launcher {
    [STAThread]
    static int Main() {
        try {
            using (var mutex = new Mutex(false, @"Local\WinOptimus.Update.RaimundoAlexandre")) {
                bool acquired;
                try { acquired = mutex.WaitOne(0); } catch (AbandonedMutexException) { acquired = true; }
                if (!acquired) { MessageBox.Show("Atualização em andamento. Aguarde a conclusão.", "WinOptimus"); return 1; }
                try {
                    string root = AppDomain.CurrentDomain.BaseDirectory;
                    string dir = Path.Combine(root, "App");
                    string slot = File.ReadAllText(Path.Combine(dir, "current.txt")).Trim();
                    if (slot != "A" && slot != "B") throw new Exception("Instalação inválida.");
                    string exe = Path.Combine(dir, slot, "WinOptimus.exe");
                    var info = new ProcessStartInfo(exe);
                    info.WorkingDirectory = root;
                    info.UseShellExecute = true;
                    Process.Start(info);
                    return 0;
                } finally { mutex.ReleaseMutex(); }
            }
        } catch (Exception e) {
            MessageBox.Show("Não foi possível iniciar o WinOptimus. " + e.Message + "\nUse o instalador oficial para reparar.", "WinOptimus");
            return 1;
        }
    }
}
