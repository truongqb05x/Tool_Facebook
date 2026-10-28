using FPlusClone.Models;
using FPlusClone.Utils;
using FPlusClone.Views;
using System.Windows.Input;
using System.Linq;
using Microsoft.Win32; // for OpenFileDialog
using System.IO;

namespace FPlusClone.ViewModels
{
    public class TabJoinGroupViewModel : BaseTabViewModel
    {
        private string _groupUids;
        public string GroupUids
        {
            get => _groupUids;
            set { if (_groupUids != value) { _groupUids = value; OnPropertyChanged(); } }
        }

        private int _delayMin = 5;
        public int DelayMin
        {
            get => _delayMin;
            set { if (_delayMin != value) { _delayMin = value; OnPropertyChanged(); } }
        }

        private int _delayMax = 10;
        public int DelayMax
        {
            get => _delayMax;
            set { if (_delayMax != value) { _delayMax = value; OnPropertyChanged(); } }
        }

        private int _maxThreads = 3;
        public int MaxThreads
        {
            get => _maxThreads;
            set { if (_maxThreads != value) { _maxThreads = value; OnPropertyChanged(); } }
        }

        private bool _isResetDcom;
        public bool IsResetDcom
        {
            get => _isResetDcom;
            set { if (_isResetDcom != value) { _isResetDcom = value; OnPropertyChanged(); } }
        }

        private int _resetDcomAfter = 5;
        public int ResetDcomAfter
        {
            get => _resetDcomAfter;
            set { if (_resetDcomAfter != value) { _resetDcomAfter = value; OnPropertyChanged(); } }
        }

        private bool _isMobileFacebook;
        public bool IsMobileFacebook
        {
            get => _isMobileFacebook;
            set
            {
                if (_isMobileFacebook != value)
                {
                    _isMobileFacebook = value;
                    OnPropertyChanged();
                    OnPropertyChanged(nameof(IsWwwFacebook));
                }
            }
        }

        public bool IsWwwFacebook
        {
            get => !_isMobileFacebook;
            set
            {
                if (value)
                {
                    IsMobileFacebook = false;
                }
                else
                {
                    IsMobileFacebook = true;
                }
            }
        }

        public ICommand LoadGroupIdsCommand { get; }
        public ICommand StartTaskCommand { get; }
        public ICommand StopTaskCommand { get; }

        public TabJoinGroupViewModel()
        {
            LoadUIConfig();
            LoadGroupIdsCommand = new RelayCommand(_ => ExecuteLoadGroupIds());
            StartTaskCommand = new RelayCommand(_ => ExecuteStartTask(), _ => !IsRunning);
            StopTaskCommand = new RelayCommand(_ => ExecuteStopTask(), _ => IsRunning);
        }

        private void SaveUIConfig()
        {
            try
            {
                var config = new System.Collections.Generic.Dictionary<string, object>
                {
                    { "GroupUids", GroupUids ?? "" },
                    { "DelayMin", DelayMin },
                    { "DelayMax", DelayMax },
                    { "MaxThreads", MaxThreads },
                    { "IsResetDcom", IsResetDcom },
                    { "ResetDcomAfter", ResetDcomAfter },
                    { "IsRepeat", IsRepeat },
                    { "RepeatCount", RepeatCount },
                    { "IsMobileFacebook", IsMobileFacebook }
                };
                string json = System.Text.Json.JsonSerializer.Serialize(config);
                System.IO.File.WriteAllText("join_group_ui_settings.json", json);
            }
            catch { }
        }

        private void LoadUIConfig()
        {
            try
            {
                if (System.IO.File.Exists("join_group_ui_settings.json"))
                {
                    string json = System.IO.File.ReadAllText("join_group_ui_settings.json");
                    var config = System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, System.Text.Json.JsonElement>>(json);
                    if (config != null)
                    {
                        if (config.TryGetValue("GroupUids", out var v)) GroupUids = v.GetString() ?? "";
                        if (config.TryGetValue("DelayMin", out v)) DelayMin = v.GetInt32();
                        if (config.TryGetValue("DelayMax", out v)) DelayMax = v.GetInt32();
                        if (config.TryGetValue("MaxThreads", out v)) MaxThreads = v.GetInt32();
                        if (config.TryGetValue("IsResetDcom", out v)) IsResetDcom = v.GetBoolean();
                        if (config.TryGetValue("ResetDcomAfter", out v)) ResetDcomAfter = v.GetInt32();
                        if (config.TryGetValue("IsRepeat", out v)) IsRepeat = v.GetBoolean();
                        if (config.TryGetValue("RepeatCount", out v)) RepeatCount = v.GetInt32();
                        if (config.TryGetValue("IsMobileFacebook", out v)) IsMobileFacebook = v.GetBoolean();
                    }
                }
            }
            catch { }
        }

        private void ExecuteLoadGroupIds()
        {
            var dialog = new Microsoft.Win32.OpenFileDialog();
            dialog.Filter = "Text files (*.txt)|*.txt|All files (*.*)|*.*";
            if (dialog.ShowDialog() == true)
            {
                GroupUids = File.ReadAllText(dialog.FileName);
            }
        }

        private bool _isRunning = false;
        public bool IsRunning
        {
            get => _isRunning;
            set
            {
                if (_isRunning != value)
                {
                    _isRunning = value;
                    OnPropertyChanged();
                    StatusText = _isRunning ? "Đang chạy" : "Đã dừng";
                }
            }
        }

        private string _statusText = "Đã dừng";
        public string StatusText
        {
            get => _statusText;
            set { if (_statusText != value) { _statusText = value; OnPropertyChanged(); } }
        }

        private string _logText = "";
        public string LogText
        {
            get => _logText;
            set { if (_logText != value) { _logText = value; OnPropertyChanged(); } }
        }

        private void Log(string message)
        {
            LogText += $"[{System.DateTime.Now:HH:mm:ss}] {message}\n";
        }

        private System.Diagnostics.Process _runningProcess;

        private void ExecuteStartTask()
        {
            if (IsRunning) return;
            RefreshTaskAccountsProxy();
            SaveUIConfig();

            if (string.IsNullOrWhiteSpace(GroupUids))
            {
                System.Windows.MessageBox.Show("Vui lòng nhập danh sách Group ID!", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Warning);
                return;
            }
            var selectedTaskAccounts = TaskAccounts.Where(t => t.IsSelected).ToList();
            if (selectedTaskAccounts.Count == 0)
            {
                System.Windows.MessageBox.Show("Vui lòng chọn ít nhất một tài khoản!", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Warning);
                return;
            }

            var accountLines = ProcessHelper.BuildAccountLines(selectedTaskAccounts);

            var appSettings = SettingsViewModel.Load();
            var proxyLines = new System.Collections.Generic.List<string>();
            if (appSettings.ProxyList != null)
            {
                proxyLines = appSettings.ProxyList
                    .Split(new[] { '\r', '\n' }, System.StringSplitOptions.RemoveEmptyEntries)
                    .Where(l => !string.IsNullOrWhiteSpace(l))
                    .ToList();
            }

            var groupList = GroupUids?.Split(new[] { '\r', '\n' }, System.StringSplitOptions.RemoveEmptyEntries)
                .Where(s => !string.IsNullOrWhiteSpace(s))
                .ToList() ?? new System.Collections.Generic.List<string>();
            int totalGroups = groupList.Count > 0 ? groupList.Count : 1;

            var accountLanguages = selectedTaskAccounts
                .Where(t => t?.Account != null && !string.IsNullOrEmpty(t.Account.Uid))
                .ToDictionary(t => t.Account.Uid, t => t.Account.Language ?? "");

            var fullConfig = new
            {
                MaxThreads = MaxThreads,
                DelayAccountMin = DelayMin,
                DelayAccountMax = DelayMax,
                GroupUids = groupList,
                SelectedAccountsInfo = accountLines,
                AccountLanguages = accountLanguages,
                IsResetDcom = IsResetDcom,
                ResetDcomAfter = ResetDcomAfter,
                IsMobileFacebook = IsMobileFacebook,
                
                ProxyMethod = appSettings.ProxyMethod,
                ProxyList = proxyLines,
                KiotProxyKey = appSettings.KiotProxyKey ?? "",
                ProfilePath = appSettings.ProfilePath ?? "",
                DisableImageLoad = appSettings.DisableImageLoad
            };

            string jsonConfig = System.Text.Json.JsonSerializer.Serialize(fullConfig);

            int targetRepeats = 1;
            foreach (var acc in selectedTaskAccounts)
            {
                acc.Progress = $"0/{targetRepeats}";
            }

            IsRunning = true;
            StatusText = "Đang chạy";
            LogText = "";
            
            try
            {
                _runningProcess = new System.Diagnostics.Process();
                
                string baseDir = System.AppDomain.CurrentDomain.BaseDirectory;
                if (baseDir.Contains("bin"))
                {
                    string projectRoot = System.IO.Path.GetFullPath(System.IO.Path.Combine(baseDir, "..", "..", ".."));
                    if (System.IO.File.Exists(System.IO.Path.Combine(projectRoot, "Logic", "main.py")))
                    {
                        baseDir = projectRoot;
                    }
                }

                string configPath = System.IO.Path.Combine(baseDir, "join_group_config.json");
                System.IO.File.WriteAllText(configPath, jsonConfig);

                _runningProcess.StartInfo = new System.Diagnostics.ProcessStartInfo
                {
                    FileName = "python",
                    Arguments = $"-u Logic\\main.py 5 join_group_config.json",
                    WorkingDirectory = baseDir,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    StandardOutputEncoding = System.Text.Encoding.UTF8,
                    StandardErrorEncoding = System.Text.Encoding.UTF8
                };
                _runningProcess.StartInfo.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
                
                _runningProcess.EnableRaisingEvents = true;
                
                string errorOutput = "";
                _runningProcess.OutputDataReceived += (s, e) => 
                {
                    if (e.Data != null)
                    {
                        System.Windows.Application.Current.Dispatcher.Invoke(() => 
                        {
                            if (e.Data.Trim() == "UI_CLEAR_LOG")
                            {
                                LogText = "";
                                return;
                            }
                            LogText += e.Data + "\n";
                            if (LogText.Length > 10000)
                            {
                                LogText = LogText.Substring(LogText.Length - 5000);
                            }
                            
                            HandleCommonSignals(e.Data);
                            
                            // UI_STATUS|Die
                            var matchDie = System.Text.RegularExpressions.Regex.Match(e.Data, @"\[(.*?)\]\s*UI_STATUS\|Die");
                            if (matchDie.Success)
                            {
                                string uidStr = matchDie.Groups[1].Value.Trim();
                                var acc = TaskAccounts.FirstOrDefault(a => a.Account.Uid == uidStr);
                                if (acc != null)
                                {
                                    acc.Status = "Die";
                                    var mainVm = System.Windows.Application.Current.MainWindow?.DataContext as MainViewModel;
                                    mainVm?.UpdateAccountStatus(uidStr, "Die");
                                }
                            }
                            
                            // UI_PROGRESS_SUCCESS
                            var matchProgress = System.Text.RegularExpressions.Regex.Match(e.Data, @"\[(.*?)\]\s*UI_PROGRESS_SUCCESS");
                            if (matchProgress.Success)
                            {
                                string uidStr = matchProgress.Groups[1].Value.Trim();
                                var acc = TaskAccounts.FirstOrDefault(a => a.Account.Uid == uidStr);
                                if (acc != null)
                                {
                                    var parts = (acc.Progress ?? "").Split('/');
                                    if (parts.Length > 0 && int.TryParse(parts[0], out int currentSuccess))
                                    {
                                        int target = parts.Length > 1 && int.TryParse(parts[1], out int t) ? t : targetRepeats;
                                        acc.Progress = $"{currentSuccess + 1}/{target}";
                                    }
                                    else
                                    {
                                        acc.Progress = $"1/{targetRepeats}";
                                    }
                                    acc.Status = "Thành công";
                                }
                            }

                            // UI_LOGIN_FAILED
                            var loginFailMatch = System.Text.RegularExpressions.Regex.Match(e.Data, @"\[(.*?)\]\s*UI_LOGIN_FAILED");
                            if (loginFailMatch.Success)
                            {
                                string uidStr = loginFailMatch.Groups[1].Value.Trim();
                                var mainVm = System.Windows.Application.Current.MainWindow?.DataContext as MainViewModel;
                                mainVm?.UpdateAccountNote(uidStr, "Login Failed");
                            }

                            // UI_REMOVE
                            var removeMatch = System.Text.RegularExpressions.Regex.Match(e.Data, @"\[(.*?)\]\s*UI_REMOVE\|(.+)");
                            if (removeMatch.Success)
                            {
                                string uidStr = removeMatch.Groups[2].Value.Trim();
                                var acc = TaskAccounts.FirstOrDefault(a => a.Account.Uid == uidStr);
                                if (acc != null)
                                {
                                    TaskAccounts.Remove(acc);
                                    var mainVm = System.Windows.Application.Current.MainWindow?.DataContext as MainViewModel;
                                    mainVm?.UpdateAccountNote(uidStr, "Join Group Failed");
                                }
                            }
                        });
                    }
                };
                _runningProcess.ErrorDataReceived += (s, e) => 
                { 
                    if (e.Data != null) 
                    {
                        errorOutput += e.Data + "\n";
                        System.Windows.Application.Current.Dispatcher.Invoke(() => 
                        {
                            LogText += "[ERROR] " + e.Data + "\n";
                            if (LogText.Length > 10000)
                            {
                                LogText = LogText.Substring(LogText.Length - 5000);
                            }
                        });
                    }
                };
                
                _runningProcess.Exited += (s, e) => 
                {
                    System.Windows.Application.Current.Dispatcher.Invoke(() => 
                    {
                        IsRunning = false;
                        
                        if (_runningProcess != null && _runningProcess.HasExited && _runningProcess.ExitCode == 0)
                        {
                            StatusText = "Đã kết thúc";
                            System.Windows.MessageBox.Show("Hoàn thành tham gia nhóm!", "Thành công", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Information);
                        }
                        else
                        {
                            StatusText = "Đã dừng";
                        }
                        
                        if (!string.IsNullOrWhiteSpace(errorOutput))
                        {
                            System.Windows.MessageBox.Show("Python Error:\n" + errorOutput);
                        }
                    });
                };
                
                _runningProcess.Start();
                _runningProcess.BeginOutputReadLine();
                _runningProcess.BeginErrorReadLine();
            }
            catch (System.Exception ex)
            {
                IsRunning = false;
                StatusText = "Lỗi";
                System.Windows.MessageBox.Show("Lỗi khởi tạo python: " + ex.Message);
            }
        }

        private void ExecuteStopTask()
        {
            StopTaskProcess(_runningProcess);
            IsRunning = false;
            StatusText = "Đã dừng";
            Log("Đã dừng tham gia nhóm.");
        }
    }
}

