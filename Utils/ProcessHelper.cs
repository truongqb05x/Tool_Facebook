using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using FPlusClone.Models;

namespace FPlusClone.Utils
{
    public static class ProcessHelper
    {
        /// <summary>
        /// Định dạng một tài khoản thành chuỗi pipe-delimited chuẩn gửi sang script Python:
        /// Uid|Password|TwoFA|Cookie|Token|Email|PassEmail|Proxy
        /// </summary>
        public static string FormatAccountForPython(FacebookAccount acc, string proxy = null)
        {
            if (acc == null) return string.Empty;

            string effectiveProxy = string.Empty;
            if (!string.IsNullOrWhiteSpace(proxy)
                && !proxy.Equals("Direct", StringComparison.OrdinalIgnoreCase)
                && !proxy.StartsWith("KiotProxy", StringComparison.OrdinalIgnoreCase))
            {
                effectiveProxy = proxy.Trim();
            }
            else if (!string.IsNullOrWhiteSpace(acc.Proxy)
                && !acc.Proxy.Equals("Direct", StringComparison.OrdinalIgnoreCase)
                && !acc.Proxy.StartsWith("KiotProxy", StringComparison.OrdinalIgnoreCase))
            {
                effectiveProxy = acc.Proxy.Trim();
            }

            string lang = acc.Language ?? string.Empty;
            return $"{acc.Uid}|{acc.Password}|{acc.TwoFA}|{acc.Cookie}|{acc.Token}|{acc.Email}|{acc.PassEmail}|{effectiveProxy}|{lang}";
        }

        /// <summary>
        /// Chuyển đổi danh sách TaskAccount thành danh sách chuỗi định dạng cho Python
        /// </summary>
        public static List<string> BuildAccountLines(IEnumerable<TaskAccount> taskAccounts)
        {
            if (taskAccounts == null) return new List<string>();
            return taskAccounts
                .Where(t => t?.Account != null)
                .Select(t => FormatAccountForPython(t.Account, t.Proxy))
                .ToList();
        }

        /// <summary>
        /// Chuyển đổi danh sách FacebookAccount thành danh sách chuỗi định dạng cho Python
        /// </summary>
        public static List<string> BuildAccountLines(IEnumerable<FacebookAccount> accounts)
        {
            if (accounts == null) return new List<string>();
            return accounts
                .Where(a => a != null)
                .Select(a => FormatAccountForPython(a, a.Proxy))
                .ToList();
        }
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
