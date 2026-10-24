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
    public class TabSpamPageViewModel : BaseTabViewModel
    {
        public ObservableCollection<KeywordCommentModel> PageCommentsList { get; set; } 
            = new ObservableCollection<KeywordCommentModel>();

        private readonly string customPageCommentsFilePath = "custom_page_comments.txt";

        private string _pageList = "";
        public string PageList
        {
            get => _pageList;
            set { if (_pageList != value) { _pageList = value; OnPropertyChanged(); } }
        }

        private int _maxComments = 3;
        public int MaxComments
        {
            get => _maxComments;
            set { if (_maxComments != value) { _maxComments = value; OnPropertyChanged(); } }
        }

        private int _delayMin = 20;
        public int DelayMin
        {
            get => _delayMin;
            set { if (_delayMin != value) { _delayMin = value; OnPropertyChanged(); } }
        }

        private int _delayMax = 40;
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

        private bool _isDeleteAfterComment = true;
        public bool IsDeleteAfterComment
        {
            get => _isDeleteAfterComment;
            set { if (_isDeleteAfterComment != value) { _isDeleteAfterComment = value; OnPropertyChanged(); } }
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

        public ICommand AddPageCommentCommand { get; }
        public ICommand EditPageCommentCommand { get; }
        public ICommand DeletePageCommentCommand { get; }
        public ICommand LoadPagesCommand { get; }

        public ICommand StartTaskCommand { get; }
        public ICommand StopTaskCommand { get; }

        public TabSpamPageViewModel()
        {
            LoadData();
            LoadUIConfig();

            AddPageCommentCommand = new RelayCommand(_ =>
            {
                var window = new EditKeywordCommentWindow()
                {
                    Title = "Nội dung comment Page",
                    Owner = System.Windows.Application.Current.MainWindow
                };
                if (window.ShowDialog() == true)
                {
                    PageCommentsList.Add(new KeywordCommentModel
                    {
                        Content = window.CommentContent,
                        CommentType = window.CommentType,
                        ImagePath = window.ImagePath
                    });
                    SavePageComments();
                }
            });

            EditPageCommentCommand = new RelayCommand(obj =>
            {
                if (obj is KeywordCommentModel oldComment)
                {
                    var window = new EditKeywordCommentWindow(oldComment.Content, oldComment.CommentType, oldComment.ImagePath)
                    {
                        Title = "Nội dung comment Page",
                        Owner = System.Windows.Application.Current.MainWindow
                    };
                    if (window.ShowDialog() == true)
                    {
                        oldComment.Content = window.CommentContent;
                        oldComment.CommentType = window.CommentType;
                        oldComment.ImagePath = window.ImagePath;
                        SavePageComments();
                    }
                }
            });

            DeletePageCommentCommand = new RelayCommand(obj =>
            {
                if (obj is KeywordCommentModel comment)
                {
                    PageCommentsList.Remove(comment);
                    SavePageComments();
                }
            });

            LoadPagesCommand = new RelayCommand(_ =>
            {
                var dialog = new Microsoft.Win32.OpenFileDialog
                {
                    Title = "Chọn file danh sách Page ID",
                    Filter = "Text files (*.txt)|*.txt|All files (*.*)|*.*"
                };
                if (dialog.ShowDialog() == true)
                {
                    var text = File.ReadAllText(dialog.FileName);
                    if (!string.IsNullOrWhiteSpace(PageList))
                    {
                        PageList = PageList.TrimEnd() + "\n" + text.Trim();
                    }
                    else
                    {
                        PageList = text.Trim();
                    }
                }
            });

            StartTaskCommand = new RelayCommand(_ => ExecuteStartTask(), _ => !IsRunning);
            StopTaskCommand = new RelayCommand(_ => ExecuteStopTask(), _ => IsRunning);
        }

        private void LoadData()
        {
            // Load Comments
            if (File.Exists(customPageCommentsFilePath))
            {
                var lines = File.ReadAllLines(customPageCommentsFilePath);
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

                        PageCommentsList.Add(new KeywordCommentModel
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
                    PageCommentsList.Add(new KeywordCommentModel { Content = oldContent, CommentType = "Text" });
                }
            }

            // Load Page IDs
            if (File.Exists("resources/id_pages.txt") && string.IsNullOrWhiteSpace(PageList))
            {
                PageList = File.ReadAllText("resources/id_pages.txt").Trim();
            }
        }

        private void SavePageComments()
        {
            var lines = PageCommentsList.Select(c =>
                $"{c.CommentType}|{c.ImagePath ?? ""}|{c.Content?.Replace("\r", "")?.Replace("\n", "[NEWLINE]")}"
            ).ToArray();
            File.WriteAllLines(customPageCommentsFilePath, lines);
        }

        private void SaveUIConfig()
        {
            try
            {
                var config = new System.Collections.Generic.Dictionary<string, object>
                {
                    { "PageList", PageList ?? "" },
                    { "MaxComments", MaxComments },
                    { "DelayMin", DelayMin },
                    { "DelayMax", DelayMax },
                    { "EditAfterPost", EditAfterPost },
                    { "IsDeleteAfterComment", IsDeleteAfterComment },
                    { "MaxThreads", MaxThreads },
                    { "IsResetDcom", IsResetDcom },
                    { "ResetDcomAfter", ResetDcomAfter },
                    { "IsRepeat", IsRepeat },
                    { "RepeatCount", RepeatCount },
                    { "ActionBeforePost", ActionBeforePost },
                    { "ActionAfterPost", ActionAfterPost },
                    { "IsStopOnCheckpoint", IsStopOnCheckpoint },
                    { "StopOnCheckpointCount", StopOnCheckpointCount }
                };
                string json = System.Text.Json.JsonSerializer.Serialize(config);
                System.IO.File.WriteAllText("spam_page_ui_settings.json", json);
            }
            catch { }
        }

        private void LoadUIConfig()
        {
            try
            {
                if (System.IO.File.Exists("spam_page_ui_settings.json"))
                {
                    string json = System.IO.File.ReadAllText("spam_page_ui_settings.json");
                    var config = System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, System.Text.Json.JsonElement>>(json);
                    if (config != null)
                    {
                        if (config.TryGetValue("PageList", out var v)) PageList = v.GetString() ?? "";
                        if (config.TryGetValue("MaxComments", out v)) MaxComments = v.GetInt32();
                        if (config.TryGetValue("DelayMin", out v)) DelayMin = v.GetInt32();
                        if (config.TryGetValue("DelayMax", out v)) DelayMax = v.GetInt32();
                        if (config.TryGetValue("EditAfterPost", out v)) EditAfterPost = v.GetBoolean();
                        if (config.TryGetValue("IsDeleteAfterComment", out v)) IsDeleteAfterComment = v.GetBoolean();
                        if (config.TryGetValue("MaxThreads", out v)) MaxThreads = v.GetInt32();
                        if (config.TryGetValue("IsResetDcom", out v)) IsResetDcom = v.GetBoolean();
                        if (config.TryGetValue("ResetDcomAfter", out v)) ResetDcomAfter = v.GetInt32();
                        if (config.TryGetValue("IsRepeat", out v)) IsRepeat = v.GetBoolean();
                        if (config.TryGetValue("RepeatCount", out v)) RepeatCount = v.GetInt32();
                        if (config.TryGetValue("ActionBeforePost", out v)) ActionBeforePost = v.GetBoolean();
                        if (config.TryGetValue("ActionAfterPost", out v)) ActionAfterPost = v.GetBoolean();
                        if (config.TryGetValue("IsStopOnCheckpoint", out v)) IsStopOnCheckpoint = v.GetBoolean();
                        if (config.TryGetValue("StopOnCheckpointCount", out v)) StopOnCheckpointCount = v.GetInt32();
                    }
                }
            }
            catch { }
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
            RefreshTaskAccountsProxy();
            SaveUIConfig();
            SavePageComments();

            if (string.IsNullOrWhiteSpace(PageList))
            {
                System.Windows.MessageBox.Show("Vui lòng nhập danh sách Page ID / Link!", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Warning);
                return;
            }

            if (PageCommentsList.Count == 0)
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

            var pageItems = PageList?.Split(new[] { '\r', '\n' }, System.StringSplitOptions.RemoveEmptyEntries)
                                     .Select(p => p.Trim())
                                     .Where(p => !string.IsNullOrEmpty(p))
                                     .ToList() ?? new System.Collections.Generic.List<string>();

            var fullConfig = new
            {
                MaxThreads = MaxThreads,
                MaxCommentsPerAcc = MaxComments,
                DelayAccountMin = DelayMin,
                DelayAccountMax = DelayMax,
                EditAfterPost = EditAfterPost,
                IsDeleteAfterComment = IsDeleteAfterComment,
                PageList = pageItems,
                CommentsList = PageCommentsList.Select(c => new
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
                ActionBeforePost = ActionBeforePost,
                ConfigBeforePost = ConfigBeforePost,
                ActionAfterPost = ActionAfterPost,
                ConfigAfterPost = ConfigAfterPost,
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
            Log("Bắt đầu comment page...");
            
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

                string configPath = System.IO.Path.Combine(baseDir, "spam_page_config.json");
                System.IO.File.WriteAllText(configPath, jsonConfig);

                string resourcesDir = System.IO.Path.Combine(baseDir, "resources");
                if (!System.IO.Directory.Exists(resourcesDir)) System.IO.Directory.CreateDirectory(resourcesDir);
                
                // Fallback files
                string pagesFilePath = System.IO.Path.Combine(resourcesDir, "id_pages.txt");
                System.IO.File.WriteAllLines(pagesFilePath, pageItems);

                var firstTextComment = PageCommentsList.FirstOrDefault(c => c.CommentType == "Text")?.Content ?? "";
                string editSttPath = System.IO.Path.Combine(resourcesDir, "edit_stt.txt");
                System.IO.File.WriteAllText(editSttPath, firstTextComment);

                _runningProcess.StartInfo = new System.Diagnostics.ProcessStartInfo
                {
                    FileName = "python",
                    Arguments = $"-u Logic\\main.py 8 spam_page_config.json",
                    WorkingDirectory = baseDir,
                    UseShellExecute = false,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    CreateNoWindow = true,
                    StandardOutputEncoding = System.Text.Encoding.UTF8,
                    StandardErrorEncoding = System.Text.Encoding.UTF8
                };

                _runningProcess.EnableRaisingEvents = true;

                _runningProcess.OutputDataReceived += (s, e) =>
                {
                    if (!string.IsNullOrEmpty(e.Data))
                    {
                        System.Windows.Application.Current.Dispatcher.Invoke(() =>
                        {
                            string data = e.Data;
                            if (data.Contains("UI_CLEAR_LOG"))
                            {
                                LogText = "";
                                return;
                            }
                            HandleCommonSignals(data);
                            if (data.Contains("UI_PROGRESS_SUCCESS"))
                            {
                                var match = System.Text.RegularExpressions.Regex.Match(data, @"\[(.*?)\]");
                                if (match.Success)
                                {
                                    string uid = match.Groups[1].Value;
                                    var acc = TaskAccounts.FirstOrDefault(a => a.Account.Uid == uid);
                                    if (acc != null)
                                    {
                                        int cur = 0;
                                        if (acc.Progress != null && acc.Progress.Contains("/"))
                                        {
                                            int.TryParse(acc.Progress.Split('/')[0], out cur);
                                        }
                                        cur++;
                                        acc.Progress = $"{cur}/{targetRepeats}";
                                    }
                                }
                                return;
                            }

                            if (data.Contains("UI_STATUS|"))
                            {
                                var match = System.Text.RegularExpressions.Regex.Match(data, @"\[(.*?)\]\s*UI_STATUS\|(.*)");
                                if (match.Success)
                                {
                                    string uid = match.Groups[1].Value;
                                    string st = match.Groups[2].Value.Trim();
                                    var acc = TaskAccounts.FirstOrDefault(a => a.Account.Uid == uid);
                                    if (acc != null)
                                    {
                                        acc.Status = st;
                                    }
                                }
                                return;
                            }

                            // UI_STOP_TOOL
                            if (data.Contains("UI_STOP_TOOL"))
                            {
                                ExecuteStopTask();
                                System.Windows.MessageBox.Show($"Đã tạm dừng tiến trình do số tài khoản bị checkpoint đạt giới hạn ({StopOnCheckpointCount})!", "Cảnh báo Checkpoint", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Warning);
                                return;
                            }

                            Log(data);
                        });
                    }
                };

                _runningProcess.ErrorDataReceived += (s, e) =>
                {
                    if (!string.IsNullOrEmpty(e.Data))
                    {
                        System.Windows.Application.Current.Dispatcher.Invoke(() =>
                        {
                            Log("[ERROR] " + e.Data);
                        });
                    }
                };

                _runningProcess.Exited += (s, e) =>
                {
                    System.Windows.Application.Current.Dispatcher.Invoke(() =>
                    {
                        IsRunning = false;
                        StatusText = "Đã kết thúc";
                        Log("Tiến trình đã kết thúc.");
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
                Log("Lỗi khởi chạy: " + ex.Message);
            }
        }

        private void ExecuteStopTask()
        {
            if (!IsRunning) return;

            StopTaskProcess(_runningProcess);
            IsRunning = false;
            StatusText = "Đã dừng";
            Log("Đã dừng tiến trình bởi người dùng.");
        }
    }
}

