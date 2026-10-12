using System.Collections.ObjectModel;
using System.Windows.Input;
using System.Linq;
using Microsoft.Win32;
using System.IO;
using FPlusClone.Views;

namespace FPlusClone.ViewModels
{
    public class TabChangeInfoViewModel : BaseTabViewModel
    {
        private bool _isUpAvatar = false;
        public bool IsUpAvatar
        {
            get => _isUpAvatar;
            set { if (_isUpAvatar != value) { _isUpAvatar = value; OnPropertyChanged(); } }
        }

        private bool _isSkipIfHasAvatar = false;
        public bool IsSkipIfHasAvatar
        {
            get => _isSkipIfHasAvatar;
            set { if (_isSkipIfHasAvatar != value) { _isSkipIfHasAvatar = value; OnPropertyChanged(); } }
        }

        private bool _isChangeName = false;
        public bool IsChangeName
        {
            get => _isChangeName;
            set { if (_isChangeName != value) { _isChangeName = value; OnPropertyChanged(); } }
        }

        private bool _isChangeCityNow = false;
        public bool IsChangeCityNow
        {
            get => _isChangeCityNow;
            set { if (_isChangeCityNow != value) { _isChangeCityNow = value; OnPropertyChanged(); } }
        }

        private bool _isChangeHometown = false;
        public bool IsChangeHometown
        {
            get => _isChangeHometown;
            set { if (_isChangeHometown != value) { _isChangeHometown = value; OnPropertyChanged(); } }
        }

        private bool _isChangeHighSchool = false;
        public bool IsChangeHighSchool
        {
            get => _isChangeHighSchool;
            set { if (_isChangeHighSchool != value) { _isChangeHighSchool = value; OnPropertyChanged(); } }
        }

        private bool _isChangeUniversity = false;
        public bool IsChangeUniversity
        {
            get => _isChangeUniversity;
            set { if (_isChangeUniversity != value) { _isChangeUniversity = value; OnPropertyChanged(); } }
        }

        private bool _isChangeRelationship = false;
        public bool IsChangeRelationship
        {
            get => _isChangeRelationship;
            set { if (_isChangeRelationship != value) { _isChangeRelationship = value; OnPropertyChanged(); } }
        }

        private bool _isTurnOn2fa = false;
        public bool IsTurnOn2fa
        {
            get => _isTurnOn2fa;
            set { if (_isTurnOn2fa != value) { _isTurnOn2fa = value; OnPropertyChanged(); } }
        }

        private string _avatarFolderPath = "";
        public string AvatarFolderPath
        {
            get => _avatarFolderPath;
            set { if (_avatarFolderPath != value) { _avatarFolderPath = value; OnPropertyChanged(); } }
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

        public ICommand StartTaskCommand { get; }
        public ICommand StopTaskCommand { get; }
        public ICommand SelectAvatarFolderCommand { get; }

        public TabChangeInfoViewModel()
        {
            LoadUIConfig();
            StartTaskCommand = new RelayCommand(_ => ExecuteStartTask(), _ => !IsRunning);
            StopTaskCommand = new RelayCommand(_ => ExecuteStopTask(), _ => IsRunning);
            SelectAvatarFolderCommand = new RelayCommand(_ => ExecuteSelectAvatarFolder());
        }

        private void SaveUIConfig()
        {
            try
            {
                var config = new System.Collections.Generic.Dictionary<string, object>
                {
                    { "IsUpAvatar", IsUpAvatar },
                    { "IsSkipIfHasAvatar", IsSkipIfHasAvatar },
                    { "IsChangeName", IsChangeName },
                    { "IsChangeCityNow", IsChangeCityNow },
                    { "IsChangeHometown", IsChangeHometown },
                    { "IsChangeHighSchool", IsChangeHighSchool },
                    { "IsChangeUniversity", IsChangeUniversity },
                    { "IsChangeRelationship", IsChangeRelationship },
                    { "IsTurnOn2fa", IsTurnOn2fa },
                    { "AvatarFolderPath", AvatarFolderPath ?? "" },
                    { "MaxThreads", MaxThreads },
                    { "IsResetDcom", IsResetDcom },
                    { "ResetDcomAfter", ResetDcomAfter },
                    { "IsRepeat", IsRepeat },
                    { "RepeatCount", RepeatCount }
                };
                string json = System.Text.Json.JsonSerializer.Serialize(config);
                System.IO.File.WriteAllText("change_info_ui_settings.json", json);
            }
            catch { }
        }

        private void LoadUIConfig()
        {
            try
            {
                if (System.IO.File.Exists("change_info_ui_settings.json"))
                {
                    string json = System.IO.File.ReadAllText("change_info_ui_settings.json");
                    var config = System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, System.Text.Json.JsonElement>>(json);
                    if (config != null)
                    {
                        if (config.TryGetValue("IsUpAvatar", out var v)) IsUpAvatar = v.GetBoolean();
                        if (config.TryGetValue("IsSkipIfHasAvatar", out v)) IsSkipIfHasAvatar = v.GetBoolean();
                        if (config.TryGetValue("IsChangeName", out v)) IsChangeName = v.GetBoolean();
                        if (config.TryGetValue("IsChangeCityNow", out v)) IsChangeCityNow = v.GetBoolean();
                        if (config.TryGetValue("IsChangeHometown", out v)) IsChangeHometown = v.GetBoolean();
                        if (config.TryGetValue("IsChangeHighSchool", out v)) IsChangeHighSchool = v.GetBoolean();
                        if (config.TryGetValue("IsChangeUniversity", out v)) IsChangeUniversity = v.GetBoolean();
                        if (config.TryGetValue("IsChangeRelationship", out v)) IsChangeRelationship = v.GetBoolean();
                        if (config.TryGetValue("IsTurnOn2fa", out v)) IsTurnOn2fa = v.GetBoolean();
                        if (config.TryGetValue("AvatarFolderPath", out v)) AvatarFolderPath = v.GetString() ?? "";
                        if (config.TryGetValue("MaxThreads", out v)) MaxThreads = v.GetInt32();
                        if (config.TryGetValue("IsResetDcom", out v)) IsResetDcom = v.GetBoolean();
                        if (config.TryGetValue("ResetDcomAfter", out v)) ResetDcomAfter = v.GetInt32();
                        if (config.TryGetValue("IsRepeat", out v)) IsRepeat = v.GetBoolean();
                        if (config.TryGetValue("RepeatCount", out v)) RepeatCount = v.GetInt32();
                    }
                }
            }
            catch { }
        }

        private void ExecuteSelectAvatarFolder()
        {
            var dialog = new Microsoft.Win32.OpenFolderDialog
            {
                Title = "Chọn thư mục chứa ảnh Avatar"
            };
            if (dialog.ShowDialog() == true)
            {
                AvatarFolderPath = dialog.FolderName;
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
                    System.Windows.Application.Current.Dispatcher.Invoke(() => System.Windows.Input.CommandManager.InvalidateRequerySuggested());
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
            SaveUIConfig();

            var selectedTaskAccounts = TaskAccounts.Where(t => t.IsSelected).ToList();
            if (selectedTaskAccounts.Count == 0)
            {
                System.Windows.MessageBox.Show("Vui lòng chọn ít nhất một tài khoản!", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Warning);
                return;
            }

            if (IsUpAvatar && string.IsNullOrWhiteSpace(AvatarFolderPath))
            {
                System.Windows.MessageBox.Show("Vui lòng chọn thư mục chứa ảnh Avatar!", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Warning);
                return;
            }

            var accountLines = selectedTaskAccounts.Select(t => 
                $"{t.Account.Uid}|{t.Account.Password}|{t.Account.TwoFA}|{t.Account.Cookie}|{t.Account.Token}"
            ).ToList();

            var appSettings = SettingsViewModel.Load();
            var proxyLines = new System.Collections.Generic.List<string>();
            if (appSettings.ProxyList != null)
            {
                proxyLines = appSettings.ProxyList
                    .Split(new[] { '\r', '\n' }, System.StringSplitOptions.RemoveEmptyEntries)
                    .Where(l => !string.IsNullOrWhiteSpace(l))
                    .ToList();
            }

            var fullConfig = new
            {
                MaxThreads = MaxThreads,
                IsUpAvatar = IsUpAvatar,
                IsSkipIfHasAvatar = IsSkipIfHasAvatar,
                AvatarFolderPath = AvatarFolderPath,
                IsChangeName = IsChangeName,
                IsChangeCityNow = IsChangeCityNow,
                IsChangeHometown = IsChangeHometown,
                IsChangeHighSchool = IsChangeHighSchool,
                IsChangeUniversity = IsChangeUniversity,
                IsChangeRelationship = IsChangeRelationship,
                IsTurnOn2fa = IsTurnOn2fa,
                SelectedAccountsInfo = accountLines,
                IsResetDcom = IsResetDcom,
                ResetDcomAfter = ResetDcomAfter,
                ProxyMethod = appSettings.ProxyMethod,
                ProxyList = proxyLines,
                KiotProxyKey = appSettings.KiotProxyKey ?? "",
                ProfilePath = appSettings.ProfilePath ?? "",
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
            Log("Bắt đầu thay đổi thông tin (Change Info)...");
            
            try
            {
                _runningProcess = new System.Diagnostics.Process();
                
                string baseDir = System.AppDomain.CurrentDomain.BaseDirectory;
                string mainPyPath = System.IO.Path.Combine(baseDir, "Logic", "main.py");
                if (!System.IO.File.Exists(mainPyPath) && baseDir.Contains("bin"))
                {
                    baseDir = System.IO.Path.GetFullPath(System.IO.Path.Combine(baseDir, "..", "..", ".."));
                }

                string configPath = System.IO.Path.Combine(baseDir, "change_info_config.json");
                System.IO.File.WriteAllText(configPath, jsonConfig);

                _runningProcess.StartInfo = new System.Diagnostics.ProcessStartInfo
                {
                    FileName = "python",
                    Arguments = $"-u Logic\\main.py 10 change_info_config.json",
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
                            if (LogText.Length > 10000) LogText = LogText.Substring(LogText.Length - 5000);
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
                                        int total = parts.Length > 1 && int.TryParse(parts[1], out int t) ? t : targetRepeats;
                                        acc.Progress = $"{currentSuccess + 1}/{total}";
                                    }
                                    else
                                    {
                                        acc.Progress = $"1/{targetRepeats}";
                                    }
                                    acc.Status = "Thành công";
                                }
                            }
                            
                            var match2FA = System.Text.RegularExpressions.Regex.Match(e.Data, @"\[(.*?)\]\s*UI_2FA_UPDATED\|(.*)");
                            if (match2FA.Success)
                            {
                                string uidStr = match2FA.Groups[1].Value.Trim();
                                string new2fa = match2FA.Groups[2].Value.Trim();
                                var acc = TaskAccounts.FirstOrDefault(a => a.Account.Uid == uidStr);
                                if (acc != null) 
                                {
                                    acc.Account.TwoFA = new2fa;
                                    var mainVm = System.Windows.Application.Current.MainWindow.DataContext as MainViewModel;
                                    mainVm?.UpdateAccount2FA(uidStr, new2fa);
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
                            if (LogText.Length > 10000) LogText = LogText.Substring(LogText.Length - 5000);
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
                            System.Windows.MessageBox.Show("Hoàn thành thay đổi thông tin!", "Thành công", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Information);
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
            if (_runningProcess != null && !_runningProcess.HasExited)
            {
                try { _runningProcess.Kill(); } catch { }
            }
            try
            {
                System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo
                {
                    FileName = "taskkill",
                    Arguments = "/F /IM chrome.exe /T",
                    CreateNoWindow = true,
                    UseShellExecute = false
                });
                System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo
                {
                    FileName = "taskkill",
                    Arguments = "/F /IM chromedriver.exe /T",
                    CreateNoWindow = true,
                    UseShellExecute = false
                });
            }
            catch { }

            IsRunning = false;
            StatusText = "Đã dừng";
            Log("Đã dừng tác vụ Change Info.");
        }
    }
}
