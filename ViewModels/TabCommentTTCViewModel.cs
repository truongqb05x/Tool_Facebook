using System;
using System.Collections.ObjectModel;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Input;
using FPlusClone.Models;
using FPlusClone.Views;

namespace FPlusClone.ViewModels
{
    public class TabCommentTTCViewModel : BaseTabViewModel
    {
        private readonly string _commentsFilePath = "ttc_comments.json";

        private void LoadData()
        {
            try
            {
                if (File.Exists(_commentsFilePath))
                {
                    var json = File.ReadAllText(_commentsFilePath);
                    var items = JsonSerializer.Deserialize<ObservableCollection<TtcCommentModel>>(json);
                    if (items != null)
                    {
                        TtcCommentsList.Clear();
                        foreach (var it in items) TtcCommentsList.Add(it);
                    }
                }
            }
            catch (Exception ex)
            {
                AppendLog($"Lỗi tải comments TTC: {ex.Message}");
            }
        }

        private void SaveComments()
        {
            try
            {
                var json = JsonSerializer.Serialize(TtcCommentsList, new JsonSerializerOptions { WriteIndented = true });
                File.WriteAllText(_commentsFilePath, json);
            }
            catch (Exception ex)
            {
                AppendLog($"Lỗi lưu comments TTC: {ex.Message}");
            }
        }
        private readonly string _configFilePath = "ttc_ui_config.json";

        public ObservableCollection<TtcCommentModel> TtcCommentsList { get; set; } 
            = new ObservableCollection<TtcCommentModel>();

        private string _ttcAccessToken = "";
        public string TtcAccessToken
        {
            get => _ttcAccessToken;
            set { if (_ttcAccessToken != value) { _ttcAccessToken = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private int _maxComments = 5;
        public int MaxComments
        {
            get => _maxComments;
            set { if (_maxComments != value) { _maxComments = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private int _delayMin = 15;
        public int DelayMin
        {
            get => _delayMin;
            set { if (_delayMin != value) { _delayMin = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private int _delayMax = 30;
        public int DelayMax
        {
            get => _delayMax;
            set { if (_delayMax != value) { _delayMax = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private int _maxThreads = 3;
        public int MaxThreads
        {
            get => _maxThreads;
            set { if (_maxThreads != value) { _maxThreads = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private bool _isResetDcom;
        public bool IsResetDcom
        {
            get => _isResetDcom;
            set { if (_isResetDcom != value) { _isResetDcom = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private int _resetDcomAfter = 5;
        public int ResetDcomAfter
        {
            get => _resetDcomAfter;
            set { if (_resetDcomAfter != value) { _resetDcomAfter = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private string _logText = "";
        public string LogText
        {
            get => _logText;
            set { if (_logText != value) { _logText = value; OnPropertyChanged(); } }
        }

        private bool _isRunning;
        public bool IsRunning
        {
            get => _isRunning;
            set { if (_isRunning != value) { _isRunning = value; OnPropertyChanged(); } }
        }

        public ICommand AddCommentCommand { get; }
        public ICommand EditCommentCommand { get; }
        public ICommand DeleteCommentCommand { get; }
        public ICommand CheckTokenCommand { get; }
        public ICommand StartTaskCommand { get; }
        public ICommand StopTaskCommand { get; }

        public TabCommentTTCViewModel()
        {
            LoadData();
            LoadUIConfig();

            AddCommentCommand = new RelayCommand(_ =>
            {
                var window = new EditTtcCommentWindow
                {
                    Owner = Application.Current.MainWindow
                };
                if (window.ShowDialog() == true && window.ResultComment != null)
                {
                    TtcCommentsList.Add(window.ResultComment);
                    SaveComments();
                }
            });

            EditCommentCommand = new RelayCommand(obj =>
            {
                if (obj is TtcCommentModel item)
                {
                    var window = new EditTtcCommentWindow(item)
                    {
                        Owner = Application.Current.MainWindow
                    };
                    if (window.ShowDialog() == true && window.ResultComment != null)
                    {
                        item.Content = window.ResultComment.Content;
                        item.CommentType = window.ResultComment.CommentType;
                        item.ImagePath = window.ResultComment.ImagePath;
                        SaveComments();
                    }
                }
            });

            DeleteCommentCommand = new RelayCommand(obj =>
            {
                if (obj is TtcCommentModel item)
                {
                    TtcCommentsList.Remove(item);
                    SaveComments();
                }
            });

            CheckTokenCommand = new RelayCommand(async _ => await CheckTtcTokenAsync());

            StartTaskCommand = new RelayCommand(_ => ExecuteStartTask(), _ => !IsRunning);
            StopTaskCommand = new RelayCommand(_ => ExecuteStopTask(), _ => IsRunning);
        }

        private async Task CheckTtcTokenAsync()
        {
            if (string.IsNullOrWhiteSpace(TtcAccessToken))
            {
                MessageBox.Show("Vui lòng nhập Access Token Tương Tác Chéo!", "Cảnh báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            try
            {
                AppendLog("Đang kiểm tra kết nối tới TuongTacCheo...");
                using var client = new HttpClient();
                var content = new System.Net.Http.FormUrlEncodedContent(new[]
                {
                    new System.Collections.Generic.KeyValuePair<string, string>("access_token", TtcAccessToken.Trim())
                });

                var response = await client.PostAsync("https://tuongtaccheo.com/logintoken.php", content);
                var body = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode && !body.Contains("error", StringComparison.OrdinalIgnoreCase))
                {
                    AppendLog("✅ Kết nối TTC thành công! Token hợp lệ.");
                    MessageBox.Show("Kết nối API TuongTacCheo thành công!", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Information);
                }
                else
                {
                    AppendLog("❌ Token TTC không hợp lệ hoặc tài khoản bị khóa.");
                    MessageBox.Show("Token TTC không hợp lệ!", "Lỗi", MessageBoxButton.OK, MessageBoxImage.Error);
                }
            }
            catch (Exception ex)
            {
                AppendLog($"❌ Lỗi kiểm tra Token: {ex.Message}");
                MessageBox.Show($"Lỗi kết nối TTC: {ex.Message}", "Lỗi", MessageBoxButton.OK, MessageBoxImage.Error);
            }
        }

        private System.Diagnostics.Process _runningProcess;

        private void ExecuteStartTask()
        {
            var selectedAccs = TaskAccounts.Where(a => a.IsSelected).ToList();
            if (selectedAccs.Count == 0)
            {
                MessageBox.Show("Vui lòng chọn ít nhất 1 tài khoản để chạy!", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            if (string.IsNullOrWhiteSpace(TtcAccessToken))
            {
                MessageBox.Show("Vui lòng nhập Access Token Tương Tác Chéo trước khi chạy!", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            if (TtcCommentsList.Count == 0)
            {
                MessageBox.Show("Vui lòng thêm ít nhất 1 nội dung bình luận TTC!", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            var fullConfig = new
            {
                Accounts = selectedAccs.Select(a => $"{a.Account.Uid}|{a.Account.Password}|{a.Account.Cookie}|{a.Proxy}").ToList(),
                TtcAccessToken = TtcAccessToken.Trim(),
                TtcCommentsList = TtcCommentsList.Select(c => new
                {
                    Content = c.Content,
                    CommentType = c.CommentType,
                    ImagePath = c.ImagePath
                }).ToList(),
                MaxComments = MaxComments,
                MaxThreads = MaxThreads,
                DelayMin = DelayMin,
                DelayMax = DelayMax,
                IsRepeat = IsRepeat,
                RepeatCount = RepeatCount,
                IsResetDcom = IsResetDcom,
                ResetDcomAfter = ResetDcomAfter,
                ActionBeforePost = ActionBeforePost,
                ConfigBeforePost = ConfigBeforePost,
                ActionAfterPost = ActionAfterPost,
                ConfigAfterPost = ConfigAfterPost
            };

            string jsonConfig = JsonSerializer.Serialize(fullConfig, new JsonSerializerOptions { WriteIndented = true });

            int targetRepeats = (IsRepeat && RepeatCount > 0) ? RepeatCount : 1;
            foreach (var acc in selectedAccs)
                acc.Progress = $"0/{MaxComments}";

            IsRunning = true;
            LogText = "";
            AppendLog($"[HỆ THỐNG] Khởi tạo tác vụ Comment TTC với {selectedAccs.Count} tài khoản...");
            AppendLog($"[HỆ THỐNG] Số luồng: {MaxThreads} | Nghỉ: {DelayMin}-{DelayMax}s | Giới hạn: {MaxComments} bài/nick");

            try
            {
                _runningProcess = new System.Diagnostics.Process();

                string baseDir = AppDomain.CurrentDomain.BaseDirectory;
                string scriptPath = Path.Combine(baseDir, "Logic", "actions", "comment_ttc.py");
                if (!File.Exists(scriptPath) && baseDir.Contains("bin"))
                {
                    baseDir = Path.GetFullPath(Path.Combine(baseDir, "..", "..", ".."));
                }

                string configPath = Path.Combine(baseDir, "ttc_config.json");
                File.WriteAllText(configPath, jsonConfig);

                _runningProcess.StartInfo = new System.Diagnostics.ProcessStartInfo
                {
                    FileName = "python",
                    Arguments = $"-u Logic\\actions\\comment_ttc.py ttc_config.json",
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

                _runningProcess.OutputDataReceived += (s, e) =>
                {
                    if (e.Data != null)
                    {
                        Application.Current.Dispatcher.Invoke(() =>
                        {
                            if (e.Data.Trim() == "UI_CLEAR_LOG")
                            {
                                LogText = "";
                                return;
                            }
                            LogText += e.Data + "\n";
                            if (LogText.Length > 10000)
                                LogText = LogText.Substring(LogText.Length - 5000);

                            // UI_STATUS|Die
                            var matchDie = System.Text.RegularExpressions.Regex.Match(e.Data, @"\[(.*?)\]\s*UI_STATUS\|Die");
                            if (matchDie.Success)
                            {
                                string uidStr = matchDie.Groups[1].Value.Trim();
                                var acc = TaskAccounts.FirstOrDefault(a => a.Account.Uid == uidStr);
                                if (acc != null)
                                {
                                    acc.Status = "Die";
                                    var mainVm = Application.Current.MainWindow?.DataContext as MainViewModel;
                                    mainVm?.UpdateAccountStatus(uidStr, "Die");
                                }
                            }

                            // UI_STATUS|Live
                            var matchLive = System.Text.RegularExpressions.Regex.Match(e.Data, @"\[(.*?)\]\s*UI_STATUS\|Live");
                            if (matchLive.Success)
                            {
                                string uidStr = matchLive.Groups[1].Value.Trim();
                                var acc = TaskAccounts.FirstOrDefault(a => a.Account.Uid == uidStr);
                                if (acc != null)
                                {
                                    acc.Status = "Live";
                                }
                            }

                            // UI_PROGRESS_SUCCESS
                            var progressMatch = System.Text.RegularExpressions.Regex.Match(e.Data, @"\[(.*?)\]\s*UI_PROGRESS_SUCCESS");
                            if (progressMatch.Success)
                            {
                                string uidStr = progressMatch.Groups[1].Value.Trim();
                                var acc = TaskAccounts.FirstOrDefault(a => a.Account.Uid == uidStr);
                                if (acc != null)
                                {
                                    var parts = (acc.Progress ?? "").Split('/');
                                    if (parts.Length > 0 && int.TryParse(parts[0], out int currentSuccess))
                                    {
                                        int total = parts.Length > 1 && int.TryParse(parts[1], out int t) ? t : MaxComments;
                                        acc.Progress = $"{currentSuccess + 1}/{total}";
                                    }
                                    else
                                    {
                                        acc.Progress = $"1/{MaxComments}";
                                    }
                                }
                            }
                        });
                    }
                };

                _runningProcess.ErrorDataReceived += (s, e) =>
                {
                    if (e.Data != null)
                    {
                        Application.Current.Dispatcher.Invoke(() =>
                        {
                            LogText += "[ERROR] " + e.Data + "\n";
                            if (LogText.Length > 10000)
                                LogText = LogText.Substring(LogText.Length - 5000);
                        });
                    }
                };

                _runningProcess.Exited += (s, e) =>
                {
                    Application.Current.Dispatcher.Invoke(() =>
                    {
                        IsRunning = false;
                        if (_runningProcess != null && _runningProcess.HasExited && _runningProcess.ExitCode == 0)
                        {
                            MessageBox.Show("Hoàn thành tiến trình Comment TTC!", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Information);
                        }
                    });
                };

                _runningProcess.Start();
                _runningProcess.BeginOutputReadLine();
                _runningProcess.BeginErrorReadLine();
            }
            catch (Exception ex)
            {
                IsRunning = false;
                AppendLog($"❌ Không thể khởi chạy tiến trình Python: {ex.Message}");
                MessageBox.Show($"Lỗi chạy tiến trình: {ex.Message}", "Lỗi", MessageBoxButton.OK, MessageBoxImage.Error);
            }
        }

        private void ExecuteStopTask()
        {
            AppendLog("[HỆ THỐNG] Đang dừng tác vụ Comment TTC...");
            try
            {
                if (_runningProcess != null && !_runningProcess.HasExited)
                {
                    try
                    {
                        System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo
                        {
                            FileName = "taskkill",
                            Arguments = $"/F /PID {_runningProcess.Id} /T",
                            CreateNoWindow = true,
                            UseShellExecute = false
                        });
                    }
                    catch { }

                    try { _runningProcess.Kill(); } catch { }
                }
            }
            catch (Exception ex)
            {
                AppendLog($"[HỆ THỐNG] Lỗi khi dừng tiến trình: {ex.Message}");
            }
            finally
            {
                IsRunning = false;
            }
        }

        private void AppendLog(string message)
        {
            string time = DateTime.Now.ToString("HH:mm:ss");
            LogText += $"[{time}] {message}\n";
        }


        private void LoadUIConfig()
        {
            try
            {
                if (File.Exists(_configFilePath))
                {
                    var json = File.ReadAllText(_configFilePath);
                    var cfg = JsonSerializer.Deserialize<TtcUIConfig>(json);
                    if (cfg != null)
                    {
                        _ttcAccessToken = cfg.TtcAccessToken ?? "";
                        _maxComments = cfg.MaxComments > 0 ? cfg.MaxComments : 5;
                        _delayMin = cfg.DelayMin > 0 ? cfg.DelayMin : 15;
                        _delayMax = cfg.DelayMax > 0 ? cfg.DelayMax : 30;
                        _maxThreads = cfg.MaxThreads > 0 ? cfg.MaxThreads : 3;
                        _isResetDcom = cfg.IsResetDcom;
                        _resetDcomAfter = cfg.ResetDcomAfter > 0 ? cfg.ResetDcomAfter : 5;
                        IsRepeat = cfg.IsRepeat;
                        RepeatCount = cfg.RepeatCount > 0 ? cfg.RepeatCount : 1;
                        ActionBeforePost = cfg.ActionBeforePost;
                        ActionAfterPost = cfg.ActionAfterPost;

                        OnPropertyChanged(nameof(TtcAccessToken));
                        OnPropertyChanged(nameof(MaxComments));
                        OnPropertyChanged(nameof(DelayMin));
                        OnPropertyChanged(nameof(DelayMax));
                        OnPropertyChanged(nameof(MaxThreads));
                        OnPropertyChanged(nameof(IsResetDcom));
                        OnPropertyChanged(nameof(ResetDcomAfter));
                        OnPropertyChanged(nameof(IsRepeat));
                        OnPropertyChanged(nameof(RepeatCount));
                        OnPropertyChanged(nameof(ActionBeforePost));
                        OnPropertyChanged(nameof(ActionAfterPost));
                    }
                }
            }
            catch { }
        }

        private void SaveUIConfig()
        {
            try
            {
                var cfg = new TtcUIConfig
                {
                    TtcAccessToken = TtcAccessToken,
                    MaxComments = MaxComments,
                    DelayMin = DelayMin,
                    DelayMax = DelayMax,
                    MaxThreads = MaxThreads,
                    IsResetDcom = IsResetDcom,
                    ResetDcomAfter = ResetDcomAfter,
                    IsRepeat = IsRepeat,
                    RepeatCount = RepeatCount,
                    ActionBeforePost = ActionBeforePost,
                    ActionAfterPost = ActionAfterPost
                };
                var json = JsonSerializer.Serialize(cfg, new JsonSerializerOptions { WriteIndented = true });
                File.WriteAllText(_configFilePath, json);
            }
            catch { }
        }

        private class TtcUIConfig
        {
            public string TtcAccessToken { get; set; }
            public int MaxComments { get; set; }
            public int DelayMin { get; set; }
            public int DelayMax { get; set; }
            public int MaxThreads { get; set; }
            public bool IsResetDcom { get; set; }
            public int ResetDcomAfter { get; set; }
            public bool IsRepeat { get; set; }
            public int RepeatCount { get; set; }
            public bool ActionBeforePost { get; set; }
            public bool ActionAfterPost { get; set; }
        }
    }
}
