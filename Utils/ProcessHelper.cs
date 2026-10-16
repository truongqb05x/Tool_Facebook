using System;
using System.Diagnostics;
using System.IO;

namespace FPlusClone.Utils
{
    public static class ProcessHelper
    {
        /// <summary>
        /// Lấy đường dẫn thư mục gốc của project (chứa thư mục Logic)
        /// </summary>
        public static string GetProjectRootDirectory()
        {
            string baseDir = AppDomain.CurrentDomain.BaseDirectory;
            string scriptPath = Path.Combine(baseDir, "Logic");
            if (!Directory.Exists(scriptPath) && baseDir.Contains("bin"))
            {
                baseDir = Path.GetFullPath(Path.Combine(baseDir, "..", "..", ".."));
            }
            return baseDir;
        }

        /// <summary>
        /// Khởi tạo Process chạy script Python với encoding UTF-8 và redirect Standard I/O
        /// </summary>
        public static Process CreatePythonProcess(string scriptRelativePath, string configFileName, string jsonConfig)
        {
            string baseDir = GetProjectRootDirectory();
            string configPath = Path.Combine(baseDir, configFileName);
            File.WriteAllText(configPath, jsonConfig);

            var process = new Process();
            process.StartInfo = new ProcessStartInfo
            {
                FileName = "python",
                Arguments = $"-u {scriptRelativePath} {configFileName}",
                WorkingDirectory = baseDir,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                StandardOutputEncoding = System.Text.Encoding.UTF8,
                StandardErrorEncoding = System.Text.Encoding.UTF8
            };
            process.StartInfo.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
            process.EnableRaisingEvents = true;
            return process;
        }

        /// <summary>
        /// Dừng tiến trình tác vụ (Python) và dọn dẹp toàn bộ cây tiến trình Chrome, Chromedriver
        /// </summary>
        public static void StopProcessAndChrome(Process runningProcess)
        {
            if (runningProcess != null && !runningProcess.HasExited)
            {
                try
                {
                    Process.Start(new ProcessStartInfo
                    {
                        FileName = "taskkill",
                        Arguments = $"/F /PID {runningProcess.Id} /T",
                        CreateNoWindow = true,
                        UseShellExecute = false
                    });
                }
                catch { }

                try
                {
                    runningProcess.Kill();
                }
                catch { }
            }

            try
            {
                Process.Start(new ProcessStartInfo
                {
                    FileName = "taskkill",
                    Arguments = "/F /IM chrome.exe /T",
                    CreateNoWindow = true,
                    UseShellExecute = false
                });

                Process.Start(new ProcessStartInfo
                {
                    FileName = "taskkill",
                    Arguments = "/F /IM chromedriver.exe /T",
                    CreateNoWindow = true,
                    UseShellExecute = false
                });
            }
            catch { }
        }
    }
}
