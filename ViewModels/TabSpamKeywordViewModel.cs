using System.Collections.ObjectModel;
using System.Windows.Input;
using System.Linq;
using Microsoft.Win32;
using System.IO;
using FPlusClone.Utils;
using FPlusClone.Views;
using FPlusClone.Models;

namespace FPlusClone.ViewModels
{
    public class TabSpamKeywordViewModel : BaseTabViewModel
    {
        public ObservableCollection<KeywordCommentModel> KeywordCommentsList { get; set; } 
            = new ObservableCollection<KeywordCommentModel>();

        public ObservableCollection<KeywordItemModel> KeywordsList { get; set; } 
            = new ObservableCollection<KeywordItemModel>();

        private readonly string customKeywordCommentsFilePath = "custom_keyword_comments.txt";
        private readonly string customKeywordsFilePath = "custom_keywords.txt";

        private int _maxCommentsPerAcc = 5;
        public int MaxCommentsPerAcc
        {
            get => _maxCommentsPerAcc;
            set { if (_maxCommentsPerAcc != value) { _maxCommentsPerAcc = value; OnPropertyChanged(); } }
        }

        private int _delayMin = 15;
        public int DelayMin
        {
            get => _delayMin;
            set { if (_delayMin != value) { _delayMin = value; OnPropertyChanged(); } }
        }

        private int _delayMax = 30;
        public int DelayMax
        {
            get => _delayMax;
            set { if (_delayMax != value) { _delayMax = value; OnPropertyChanged(); } }
        }

        private bool _editAfterPost = true;
        public bool EditAfterPost
        {
            get => _editAfterPost;
            set { if (_editAfterPost != value) { _editAfterPost = value; OnPropertyChanged(); } }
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

        private bool _isStopOnCheckpoint;
        public bool IsStopOnCheckpoint
        {
            get => _isStopOnCheckpoint;
            set { if (_isStopOnCheckpoint != value) { _isStopOnCheckpoint = value; OnPropertyChanged(); } }
        }

        private int _stopOnCheckpointCount = 1;
        public int StopOnCheckpointCount
        {
            get => _stopOnCheckpointCount;
            set { if (_stopOnCheckpointCount != value) { _stopOnCheckpointCount = value; OnPropertyChanged(); } }
        }

        public ICommand AddKeywordCommentCommand { get; }
        public ICommand EditKeywordCommentCommand { get; }
        public ICommand DeleteKeywordCommentCommand { get; }

        public ICommand AddKeywordCommand { get; }
        public ICommand EditKeywordCommand { get; }
        public ICommand DeleteKeywordCommand { get; }
        public ICommand LoadKeywordsCommand { get; }

        public ICommand StartTaskCommand { get; }
        public ICommand StopTaskCommand { get; }

        public TabSpamKeywordViewModel()
        {
            LoadData();
            LoadUIConfig();

            AddKeywordCommentCommand = new RelayCommand(_ =>
            {
                var window = new EditKeywordCommentWindow()
                {
                    Owner = System.Windows.Application.Current.MainWindow
                };
                if (window.ShowDialog() == true)
                {
                    KeywordCommentsList.Add(new KeywordCommentModel
                    {
                        Content = window.CommentContent,
                        CommentType = window.CommentType,
                        ImagePath = window.ImagePath
                    });
                    SaveKeywordComments();
                }
            });

            EditKeywordCommentCommand = new RelayCommand(obj =>
            {
                if (obj is KeywordCommentModel oldComment)
                {
                    var window = new EditKeywordCommentWindow(oldComment.Content, oldComment.CommentType, oldComment.ImagePath)
                    {
                        Owner = System.Windows.Application.Current.MainWindow
                    };
                    if (window.ShowDialog() == true)
                    {
                        oldComment.Content = window.CommentContent;
                        oldComment.CommentType = window.CommentType;
                        oldComment.ImagePath = window.ImagePath;
                        SaveKeywordComments();
                    }
                }
            });

            DeleteKeywordCommentCommand = new RelayCommand(obj =>
            {
                if (obj is KeywordCommentModel comment)
                {
                    KeywordCommentsList.Remove(comment);
                    SaveKeywordComments();
                }
            });

            AddKeywordCommand = new RelayCommand(_ =>
            {
                var window = new EditKeywordWindow()
                {
                    Owner = System.Windows.Application.Current.MainWindow
                };
                if (window.ShowDialog() == true)
                {
                    foreach (var kw in window.KeywordsList)
                    {
                        if (!KeywordsList.Any(k => k.Keyword.Equals(kw, System.StringComparison.OrdinalIgnoreCase)))
                        {
                            KeywordsList.Add(new KeywordItemModel { Keyword = kw });
                        }
                    }
                    SaveKeywords();
                }
            });

            EditKeywordCommand = new RelayCommand(obj =>
            {
                if (obj is KeywordItemModel oldKw)
                {
                    var window = new EditKeywordWindow(oldKw.Keyword)
                    {
                        Owner = System.Windows.Application.Current.MainWindow
                    };
                    if (window.ShowDialog() == true && !string.IsNullOrWhiteSpace(window.SingleKeyword))
                    {
                        oldKw.Keyword = window.SingleKeyword;
                        SaveKeywords();
                    }
                }
            });

            DeleteKeywordCommand = new RelayCommand(obj =>
            {
                if (obj is KeywordItemModel kw)
                {
                    KeywordsList.Remove(kw);
                    SaveKeywords();
                }
            });

            LoadKeywordsCommand = new RelayCommand(_ =>
            {
                var dialog = new Microsoft.Win32.OpenFileDialog();
                dialog.Filter = "Text files (*.txt)|*.txt|All files (*.*)|*.*";
                if (dialog.ShowDialog() == true)
                {
                    var lines = File.ReadAllLines(dialog.FileName);
                    foreach (var l in lines)
                    {
                        string kw = l.Trim();
                        if (!string.IsNullOrEmpty(kw) && !KeywordsList.Any(k => k.Keyword.Equals(kw, System.StringComparison.OrdinalIgnoreCase)))
                        {
                            KeywordsList.Add(new KeywordItemModel { Keyword = kw });
                        }
                    }
                    SaveKeywords();
                }
            });

            StartTaskCommand = new RelayCommand(_ => ExecuteStartTask(), _ => !IsRunning);
            StopTaskCommand = new RelayCommand(_ => ExecuteStopTask(), _ => IsRunning);
        }

        private void LoadData()
        {
            // Load Comments
            if (File.Exists(customKeywordCommentsFilePath))
            {
                var lines = File.ReadAllLines(customKeywordCommentsFilePath);
                foreach (var line in lines)
                {
                    if (!string.IsNullOrWhiteSpace(line))
                    {
                        var parts = line.Split(new[] { '|' }, 3);
                        string commentType = parts.Length > 0 ? parts[0] : "Text";
                        string imagePath = parts.Length > 1 ? parts[1] : "";
                        string content = parts.Length > 2 ? parts[2].Replace("[NEWLINE]", "\n") : "";

                        if (commentType != "Text" && commentType != "Image")
                        {
                            content = (commentType + (imagePath.Length > 0 ? "|" + imagePath : "") + (content.Length > 0 ? "|" + content : "")).Replace("[NEWLINE]", "\n");
                            commentType = "Text";
                            imagePath = "";
                        }

                        KeywordCommentsList.Add(new KeywordCommentModel
                        {
                            CommentType = commentType,
                            ImagePath = imagePath,
                            Content = content
                        });
                    }
                }
            }
            else if (File.Exists("resources/edit_stt.txt"))
            {
                string oldContent = File.ReadAllText("resources/edit_stt.txt").Trim();
                if (!string.IsNullOrEmpty(oldContent))
                {
                    KeywordCommentsList.Add(new KeywordCommentModel { Content = oldContent, CommentType = "Text" });
                }
            }

            // Load Keywords
            if (File.Exists(customKeywordsFilePath))
            {
                var lines = File.ReadAllLines(customKeywordsFilePath);
                foreach (var line in lines)
                {
                    if (!string.IsNullOrWhiteSpace(line))
                    {
                        KeywordsList.Add(new KeywordItemModel { Keyword = line.Trim() });
                    }
                }
            }
            else if (File.Exists("resources/keyword.txt"))
            {
                var lines = File.ReadAllLines("resources/keyword.txt");
                foreach (var line in lines)
                {
                    if (!string.IsNullOrWhiteSpace(line))
                    {
                        KeywordsList.Add(new KeywordItemModel { Keyword = line.Trim() });
                    }
                }
            }
        }

        private void SaveKeywordComments()
        {
            var lines = KeywordCommentsList.Select(c =>
                $"{c.CommentType}|{c.ImagePath ?? ""}|{c.Content?.Replace("\r", "")?.Replace("\n", "[NEWLINE]")}"
            ).ToArray();
            File.WriteAllLines(customKeywordCommentsFilePath, lines);
        }

        private void SaveKeywords()
        {
            var lines = KeywordsList.Select(k => k.Keyword?.Trim()).Where(k => !string.IsNullOrEmpty(k)).ToArray();
            File.WriteAllLines(customKeywordsFilePath, lines);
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

        private void SaveUIConfig()
        {
            try
            {
                var config = new System.Collections.Generic.Dictionary<string, object>
                {
                    { "MaxCommentsPerAcc", MaxCommentsPerAcc },
                    { "DelayMin", DelayMin },
                    { "DelayMax", DelayMax },
                    { "EditAfterPost", EditAfterPost },
                    { "MaxThreads", MaxThreads },
                    { "IsResetDcom", IsResetDcom },
                    { "ResetDcomAfter", ResetDcomAfter },
                    { "IsRepeat", IsRepeat },
                    { "RepeatCount", RepeatCount },
                    { "IsStopOnCheckpoint", IsStopOnCheckpoint },
                    { "StopOnCheckpointCount", StopOnCheckpointCount }
                };
                string json = System.Text.Json.JsonSerializer.Serialize(config);
                System.IO.File.WriteAllText("spam_keyword_ui_settings.json", json);
            }
            catch { }
        }

        private void LoadUIConfig()
        {
            try
            {
                if (System.IO.File.Exists("spam_keyword_ui_settings.json"))
                {
                    string json = System.IO.File.ReadAllText("spam_keyword_ui_settings.json");
                    var config = System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, System.Text.Json.JsonElement>>(json);
                    if (config != null)
                    {
                        if (config.TryGetValue("MaxCommentsPerAcc", out var v)) MaxCommentsPerAcc = v.GetInt32();
                        if (config.TryGetValue("DelayMin", out v)) DelayMin = v.GetInt32();
                        if (config.TryGetValue("DelayMax", out v)) DelayMax = v.GetInt32();
                        if (config.TryGetValue("EditAfterPost", out v)) EditAfterPost = v.GetBoolean();
                        if (config.TryGetValue("MaxThreads", out v)) MaxThreads = v.GetInt32();
                        if (config.TryGetValue("IsResetDcom", out v)) IsResetDcom = v.GetBoolean();
                        if (config.TryGetValue("ResetDcomAfter", out v)) ResetDcomAfter = v.GetInt32();
                        if (config.TryGetValue("IsRepeat", out v)) IsRepeat = v.GetBoolean();
                        if (config.TryGetValue("RepeatCount", out v)) RepeatCount = v.GetInt32();
                        if (config.TryGetValue("IsStopOnCheckpoint", out v)) IsStopOnCheckpoint = v.GetBoolean();
                        if (config.TryGetValue("StopOnCheckpointCount", out v)) StopOnCheckpointCount = v.GetInt32();
                    }
                }
            }
            catch { }
        }

        private void ExecuteStartTask()
        {
            if (IsRunning) return;
            RefreshTaskAccountsProxy();
            SaveUIConfig();

            if (KeywordsList.Count == 0)
            {
                System.Windows.MessageBox.Show("Vui lòng thêm ít nhất một Từ khóa!", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Warning);
                return;
            }

            if (KeywordCommentsList.Count == 0)
            {
                System.Windows.MessageBox.Show("Vui lòng thêm ít nhất một Nội dung comment!", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Warning);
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

            var fullConfig = new
            {
                MaxThreads = MaxThreads,
                MaxCommentsPerAcc = MaxCommentsPerAcc,
                DelayAccountMin = DelayMin,
                DelayAccountMax = DelayMax,
                EditAfterPost = EditAfterPost,
                KeywordList = KeywordsList.Select(k => k.Keyword.Trim()).Where(k => !string.IsNullOrEmpty(k)).ToList(),
                CommentsList = KeywordCommentsList.Select(c => new
                {
                    c.CommentType,
                    c.ImagePath,
                    c.Content
                }).ToList(),
                SelectedAccountsInfo = accountLines,
                IsResetDcom = IsResetDcom,
                ResetDcomAfter = ResetDcomAfter,
                IsStopOnCheckpoint = IsStopOnCheckpoint,
                StopOnCheckpointCount = StopOnCheckpointCount,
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
            Log("Bắt đầu spam từ khóa...");
            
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

                string configPath = System.IO.Path.Combine(baseDir, "spam_keyword_config.json");
                System.IO.File.WriteAllText(configPath, jsonConfig);

                string resourcesDir = System.IO.Path.Combine(baseDir, "resources");
                if (!System.IO.Directory.Exists(resourcesDir)) System.IO.Directory.CreateDirectory(resourcesDir);
                string editSttPath = System.IO.Path.Combine(resourcesDir, "edit_stt.txt");
                var firstText = KeywordCommentsList.FirstOrDefault(c => c.CommentType == "Text" && !string.IsNullOrWhiteSpace(c.Content))?.Content
                                ?? KeywordCommentsList.FirstOrDefault()?.Content ?? "";
                System.IO.File.WriteAllText(editSttPath, firstText);

                _runningProcess.StartInfo = new System.Diagnostics.ProcessStartInfo
                {
                    FileName = "python",
                    Arguments = $"-u Logic\\main.py 4 spam_keyword_config.json",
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
                            HandleCommonSignals(e.Data);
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

                            // UI_STOP_TOOL
                            if (e.Data.Contains("UI_STOP_TOOL"))
                            {
                                ExecuteStopTask();
                                System.Windows.MessageBox.Show($"Đã tạm dừng tiến trình do số tài khoản bị checkpoint đạt giới hạn ({StopOnCheckpointCount})!", "Cảnh báo Checkpoint", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Warning);
                                return;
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
                            System.Windows.MessageBox.Show("Hoàn thành spam từ khóa!", "Thành công", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Information);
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
            Log("Đã dừng spam từ khóa.");
        }
    }
}

