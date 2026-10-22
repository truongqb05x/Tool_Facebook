using System;
using System.Collections.ObjectModel;
using System.IO;
using System.Linq;
using System.Windows.Input;
using Microsoft.Win32;
using FPlusClone.Models;
using FPlusClone.Views;

namespace FPlusClone.ViewModels
{
    public class TabPostGroupViewModel : BaseTabViewModel
    {
        // ══ TÙY CHỌN NHÓM ĐĂNG ══
        private bool _postToJoinedGroups = true;
        public bool PostToJoinedGroups
        {
            get => _postToJoinedGroups;
            set
            {
                if (_postToJoinedGroups != value)
                {
                    _postToJoinedGroups = value;
                    OnPropertyChanged();
                    OnPropertyChanged(nameof(PostToSpecificGroups));
                }
            }
        }

        public bool PostToSpecificGroups
        {
            get => !_postToJoinedGroups;
            set
            {
                if (_postToJoinedGroups == value)
                {
                    _postToJoinedGroups = !value;
                    OnPropertyChanged();
                    OnPropertyChanged(nameof(PostToJoinedGroups));
                }
            }
        }

        private string _groupUids = "";
        public string GroupUids
        {
            get => _groupUids;
            set { if (_groupUids != value) { _groupUids = value; OnPropertyChanged(); } }
        }

        private bool _skipAdminApprovalGroups = true;
        public bool SkipAdminApprovalGroups
        {
            get => _skipAdminApprovalGroups;
            set { if (_skipAdminApprovalGroups != value) { _skipAdminApprovalGroups = value; OnPropertyChanged(); } }
        }

        private bool _deleteGroupAfterPost = false;
        public bool DeleteGroupAfterPost
        {
            get => _deleteGroupAfterPost;
            set { if (_deleteGroupAfterPost != value) { _deleteGroupAfterPost = value; OnPropertyChanged(); } }
        }

        // ══ NỘI DUNG BÀI ĐĂNG ══
        private bool _isTextPost = true;
        public bool IsTextPost
        {
            get => _isTextPost;
            set
            {
                if (_isTextPost != value)
                {
                    _isTextPost = value;
                    OnPropertyChanged();
                    if (value) { IsImagePost = false; IsVideoPost = false; }
                }
            }
        }

        private bool _isImagePost = false;
        public bool IsImagePost
        {
            get => _isImagePost;
            set
            {
                if (_isImagePost != value)
                {
                    _isImagePost = value;
                    OnPropertyChanged();
                    if (value) { IsTextPost = false; IsVideoPost = false; }
                }
            }
        }

        private bool _isVideoPost = false;
        public bool IsVideoPost
        {
            get => _isVideoPost;
            set
            {
                if (_isVideoPost != value)
                {
                    _isVideoPost = value;
                    OnPropertyChanged();
                    if (value) { IsTextPost = false; IsImagePost = false; }
                }
            }
        }

        private string _postContent = "";
        public string PostContent
        {
            get => _postContent;
            set { if (_postContent != value) { _postContent = value; OnPropertyChanged(); } }
        }

        private string _selectedMediaPath = "";
        public string SelectedMediaPath
        {
            get => _selectedMediaPath;
            set { if (_selectedMediaPath != value) { _selectedMediaPath = value; OnPropertyChanged(); } }
        }

        private string _mediaFolderPath = "";
        public string MediaFolderPath
        {
            get => _mediaFolderPath;
            set { if (_mediaFolderPath != value) { _mediaFolderPath = value; OnPropertyChanged(); } }
        }

        // ══ CẤU HÌNH THỜI GIAN & TIẾN TRÌNH ══
        private int _maxPostsPerAcc = 3;
        public int MaxPostsPerAcc
        {
            get => _maxPostsPerAcc;
            set { if (_maxPostsPerAcc != value) { _maxPostsPerAcc = value; OnPropertyChanged(); } }
        }

        private int _delayMin = 30;
        public int DelayMin
        {
            get => _delayMin;
            set { if (_delayMin != value) { _delayMin = value; OnPropertyChanged(); } }
        }

        private int _delayMax = 60;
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



        // ══ TRẠNG THÁI & LOG ══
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

        public ObservableCollection<CustomGroupPostModel> CustomGroupPostsList { get; set; } = new ObservableCollection<CustomGroupPostModel>();
        private readonly string customGroupPostsFilePath = "custom_group_posts.txt";

        // ══ COMMANDS ══
        public ICommand StartTaskCommand { get; }
        public ICommand StopTaskCommand { get; }
        public ICommand AddCustomGroupPostCommand { get; }
        public ICommand EditCustomGroupPostCommand { get; }
        public ICommand DeleteCustomGroupPostCommand { get; }
        public ICommand LoadGroupIdsCommand { get; }
        public ICommand SelectMediaCommand { get; }
        public ICommand SelectMediaFolderCommand { get; }

        public TabPostGroupViewModel()
        {
            LoadCustomGroupPosts();

            StartTaskCommand = new RelayCommand(_ => ExecuteStartTask(), _ => !IsRunning);
            StopTaskCommand = new RelayCommand(_ => ExecuteStopTask(), _ => IsRunning);

            AddCustomGroupPostCommand = new RelayCommand(_ =>
            {
                var window = new EditCustomGroupPostWindow
                {
                    Owner = System.Windows.Application.Current.MainWindow
                };

                if (window.ShowDialog() == true)
                {
                    CustomGroupPostsList.Add(new CustomGroupPostModel
                    {
                        GroupId = window.GroupId,
                        Content = window.PostContent,
                        PostType = window.PostType,
                        MediaPath = window.MediaPath
                    });
                    SaveCustomGroupPosts();
                }
            });

            DeleteCustomGroupPostCommand = new RelayCommand(obj =>
            {
                if (obj is CustomGroupPostModel post)
                {
                    CustomGroupPostsList.Remove(post);
                    SaveCustomGroupPosts();
                }
            });

            EditCustomGroupPostCommand = new RelayCommand(obj =>
            {
                if (obj is CustomGroupPostModel oldPost)
                {
                    var window = new EditCustomGroupPostWindow(
                        oldPost.GroupId,
                        oldPost.Content,
                        oldPost.PostType,
                        oldPost.MediaPath)
                    {
                        Owner = System.Windows.Application.Current.MainWindow
                    };

                    if (window.ShowDialog() == true)
                    {
                        oldPost.GroupId = window.GroupId;
                        oldPost.Content = window.PostContent;
                        oldPost.PostType = window.PostType;
                        oldPost.MediaPath = window.MediaPath;
                        SaveCustomGroupPosts();
                    }
                }
            });

            LoadGroupIdsCommand = new RelayCommand(_ =>
            {
                var dialog = new OpenFileDialog
                {
                    Title = "Chọn file danh sách Group ID",
                    Filter = "Text files (*.txt)|*.txt|All files (*.*)|*.*"
                };
                if (dialog.ShowDialog() == true)
                {
                    var content = File.ReadAllText(dialog.FileName);
                    if (!string.IsNullOrWhiteSpace(GroupUids))
                        GroupUids = GroupUids.TrimEnd() + "\n" + content.Trim();
                    else
                        GroupUids = content.Trim();
                }
            });

            SelectMediaCommand = new RelayCommand(_ =>
            {
                var dialog = new OpenFileDialog
                {
                    Title = "Chọn file ảnh hoặc video",
                    Filter = "Media files|*.jpg;*.jpeg;*.png;*.gif;*.mp4;*.mov;*.avi|All files|*.*"
                };
                if (dialog.ShowDialog() == true)
                {
                    SelectedMediaPath = dialog.FileName;
                }
            });

            SelectMediaFolderCommand = new RelayCommand(_ =>
            {
                var dialog = new OpenFolderDialog
                {
                    Title = "Chọn thư mục chứa ảnh / video"
                };
                if (dialog.ShowDialog() == true)
                {
                    MediaFolderPath = dialog.FolderName;
                }
            });
        }

        private void LoadCustomGroupPosts()
        {
            try
            {
                if (File.Exists(customGroupPostsFilePath))
                {
                    var lines = File.ReadAllLines(customGroupPostsFilePath);
                    foreach (var line in lines)
                    {
                        if (!string.IsNullOrWhiteSpace(line))
                        {
                            var parts = line.Split(new[] { '|' }, 4);
                            string groupId = parts[0];
                            string postType = parts.Length > 1 ? parts[1] : "Text";
                            string mediaPath = parts.Length > 2 ? parts[2] : "";
                            string content = parts.Length > 3 ? parts[3].Replace("[NEWLINE]", "\n") : "";

                            CustomGroupPostsList.Add(new CustomGroupPostModel
                            {
                                GroupId = groupId,
                                PostType = postType,
                                MediaPath = mediaPath,
                                Content = content
                            });
                        }
                    }
                }
            }
            catch { }
        }

        private void SaveCustomGroupPosts()
        {
            try
            {
                var lines = CustomGroupPostsList.Select(p =>
                    $"{p.GroupId}|{p.PostType}|{p.MediaPath ?? ""}|{p.Content?.Replace("\r", "")?.Replace("\n", "[NEWLINE]")}"
                ).ToArray();
                File.WriteAllLines(customGroupPostsFilePath, lines);
            }
            catch { }
        }

        private void Log(string message)
        {
            LogText += $"[{DateTime.Now:HH:mm:ss}] {message}\n";
        }

        private System.Diagnostics.Process _runningProcess;

        private void ExecuteStartTask()
        {
            if (IsRunning) return;

            var selectedTaskAccounts = TaskAccounts.Where(a => a.IsSelected).ToList();
            if (selectedTaskAccounts.Count == 0)
            {
                System.Windows.MessageBox.Show("Vui lòng chọn ít nhất một tài khoản!", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Warning);
                return;
            }

            if (CustomGroupPostsList.Count == 0)
            {
                System.Windows.MessageBox.Show("Vui lòng thêm ít nhất một nội dung bài đăng nhóm!", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Warning);
                return;
            }

            var appSettings = SettingsViewModel.Load();
            var proxyLines = new System.Collections.Generic.List<string>();
            if (appSettings.ProxyList != null)
            {
                proxyLines = appSettings.ProxyList
                    .Split(new[] { '\r', '\n' }, System.StringSplitOptions.RemoveEmptyEntries)
                    .Where(l => !string.IsNullOrWhiteSpace(l))
                    .ToList();
            }

            var accountLines = selectedTaskAccounts.Select(a => $"{a.Account.Uid}|{a.Account.Password}|{a.Account.TwoFA}|{a.Account.Cookie}|{a.Proxy}").ToList();

            var fullConfig = new
            {
                ProfilePath = appSettings.ProfilePath ?? "",
                SelectedAccounts = selectedTaskAccounts.Select(a => a.Account.Uid).ToList(),
                SelectedAccountsInfo = accountLines,
                Accounts = accountLines,

                CustomGroupPostsList = CustomGroupPostsList.Select(p => new
                {
                    GroupId = p.GroupId,
                    PostType = p.PostType,
                    Content = p.Content,
                    MediaPath = p.MediaPath
                }).ToList(),
                MaxPostsPerAcc = MaxPostsPerAcc,
                MaxThreads = MaxThreads,
                DelayMin = DelayMin,
                DelayMax = DelayMax,
                DelayAccountMin = DelayMin,
                DelayAccountMax = DelayMax,

                IsRepeat = IsRepeat,
                RepeatCount = RepeatCount,
                IsResetDcom = IsResetDcom,
                ResetDcomAfter = ResetDcomAfter,
                ActionBeforePost = ActionBeforePost,
                ConfigBeforePost = ConfigBeforePost,
                ActionAfterPost = ActionAfterPost,
                ConfigAfterPost = ConfigAfterPost,

                // Proxy đồng nhất từ Settings
                UseProxy = appSettings.UseProxy,
                ProxyMethod = appSettings.ProxyMethod,
                ProxyList = proxyLines,
                KiotProxyKey = appSettings.KiotProxyKey ?? "",
                DisableImageLoad = appSettings.DisableImageLoad
            };

            string jsonConfig = System.Text.Json.JsonSerializer.Serialize(fullConfig);

            int targetRepeats = (IsRepeat && RepeatCount > 0) ? RepeatCount : 1;
            foreach (var acc in selectedTaskAccounts)
                acc.Progress = $"0/{targetRepeats}";

            IsRunning = true;
            StatusText = "Đang chạy";
            LogText = "";

            try
            {
                _runningProcess = FPlusClone.Utils.ProcessHelper.CreatePythonProcess(
                    "Logic\\actions\\up_post_groups.py", "post_group_config.json", jsonConfig);

                _runningProcess.OutputDataReceived += (s, e) =>
                {
                    HandleProcessOutputData(e.Data, line =>
                    {
                        if (line == "UI_CLEAR_LOG") { LogText = ""; return; }
                        LogText += line + "\n";
                        if (LogText.Length > 10000) LogText = LogText.Substring(LogText.Length - 5000);
                    }, targetRepeats);
                };

                _runningProcess.ErrorDataReceived += (s, e) =>
                {
                    if (e.Data != null)
                    {
                        System.Windows.Application.Current.Dispatcher.Invoke(() =>
                        {
                            LogText += "[ERROR] " + e.Data + "\n";
                            if (LogText.Length > 10000)
                                LogText = LogText.Substring(LogText.Length - 5000);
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
                            System.Windows.MessageBox.Show("Hoàn thành tiến trình đăng bài nhóm!", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Information);
                        }
                        else
                        {
                            StatusText = "Đã dừng";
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
                System.Windows.MessageBox.Show("Lỗi khởi tạo python: " + ex.Message, "Lỗi", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Error);
            }
        }

        private void ExecuteStopTask()
        {
            StopTaskProcess(_runningProcess);
            IsRunning = false;
            StatusText = "Đã dừng";
            Log("Đã dừng tiến trình bởi người dùng.");
        }
    }
}

