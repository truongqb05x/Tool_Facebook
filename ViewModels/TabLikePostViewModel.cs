using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Input;
using FPlusClone.Models;

namespace FPlusClone.ViewModels
{
    public class TabLikePostViewModel : BaseTabViewModel
    {
        private readonly string _configFilePath = "likepost_ui_config.json";
        private CancellationTokenSource _cts;

        #region Properties - Post IDs
        private string _postIds = "";
        public string PostIds
        {
            get => _postIds;
            set
            {
                if (_postIds != value)
                {
                    _postIds = value;
                    OnPropertyChanged();
                    OnPropertyChanged(nameof(PostIdsCount));
                    SaveUIConfig();
                }
            }
        }

        public int PostIdsCount
        {
            get
            {
                if (string.IsNullOrWhiteSpace(_postIds)) return 0;
                return _postIds.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries)
                               .Count(l => !string.IsNullOrWhiteSpace(l));
            }
        }
        #endregion

        #region Properties - Emotions (Allow multiple)
        private bool _isReactLike = true;
        public bool IsReactLike
        {
            get => _isReactLike;
            set { if (_isReactLike != value) { _isReactLike = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private bool _isReactLove = true;
        public bool IsReactLove
        {
            get => _isReactLove;
            set { if (_isReactLove != value) { _isReactLove = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private bool _isReactCare;
        public bool IsReactCare
        {
            get => _isReactCare;
            set { if (_isReactCare != value) { _isReactCare = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private bool _isReactHaha;
        public bool IsReactHaha
        {
            get => _isReactHaha;
            set { if (_isReactHaha != value) { _isReactHaha = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private bool _isReactWow;
        public bool IsReactWow
        {
            get => _isReactWow;
            set { if (_isReactWow != value) { _isReactWow = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private bool _isReactSad;
        public bool IsReactSad
        {
            get => _isReactSad;
            set { if (_isReactSad != value) { _isReactSad = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private bool _isReactAngry;
        public bool IsReactAngry
        {
            get => _isReactAngry;
            set { if (_isReactAngry != value) { _isReactAngry = value; OnPropertyChanged(); SaveUIConfig(); } }
        }
        #endregion

        #region Properties - Execution Mode (Tuần tự / Lặp)
        private bool _isSequentialMode = true;
        public bool IsSequentialMode
        {
            get => _isSequentialMode;
            set
            {
                if (_isSequentialMode != value)
                {
                    _isSequentialMode = value;
                    _isRepeatMode = !value;
                    OnPropertyChanged();
                    OnPropertyChanged(nameof(IsRepeatMode));
                    SaveUIConfig();
                }
            }
        }

        private bool _isRepeatMode;
        public bool IsRepeatMode
        {
            get => _isRepeatMode;
            set
            {
                if (_isRepeatMode != value)
                {
                    _isRepeatMode = value;
                    _isSequentialMode = !value;
                    OnPropertyChanged();
                    OnPropertyChanged(nameof(IsSequentialMode));
                    SaveUIConfig();
                }
            }
        }

        private int _postDelayMin = 3;
        public int PostDelayMin
        {
            get => _postDelayMin;
            set { if (_postDelayMin != value) { _postDelayMin = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private int _postDelayMax = 8;
        public int PostDelayMax
        {
            get => _postDelayMax;
            set { if (_postDelayMax != value) { _postDelayMax = value; OnPropertyChanged(); SaveUIConfig(); } }
        }
        #endregion

        #region Properties - General Settings
        private int _maxThreads = 3;
        public int MaxThreads
        {
            get => _maxThreads;
            set { if (_maxThreads != value) { _maxThreads = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private bool _isStopOnCheckpoint;
        public bool IsStopOnCheckpoint
        {
            get => _isStopOnCheckpoint;
            set { if (_isStopOnCheckpoint != value) { _isStopOnCheckpoint = value; OnPropertyChanged(); SaveUIConfig(); } }
        }

        private int _checkpointStopCount = 3;
        public int CheckpointStopCount
        {
            get => _checkpointStopCount;
            set { if (_checkpointStopCount != value) { _checkpointStopCount = value; OnPropertyChanged(); SaveUIConfig(); } }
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
        #endregion

        #region Status & Log
        private bool _isRunning;
        public bool IsRunning
        {
            get => _isRunning;
            set { if (_isRunning != value) { _isRunning = value; OnPropertyChanged(); } }
        }

        private string _statusText = "Sẵn sàng";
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

        public void AppendLog(string message)
        {
            Application.Current?.Dispatcher?.Invoke(() =>
            {
                if (message == "UI_CLEAR_LOG")
                {
                    LogText = "";
                    return;
                }
                string timeStr = DateTime.Now.ToString("HH:mm:ss");
                LogText += $"[{timeStr}] {message}\n";
            });
        }
        #endregion

        #region Commands
        public ICommand SelectAllReactionsCommand { get; }
        public ICommand StartTaskCommand { get; }
        public ICommand StopTaskCommand { get; }
        public ICommand ClearLogCommand { get; }
        #endregion

        public TabLikePostViewModel()
        {
            LoadUIConfig();

            SelectAllReactionsCommand = new RelayCommand(_ => SetAllReactions(true));
            StartTaskCommand = new RelayCommand(_ => ExecuteStartTask(), _ => !IsRunning);
            StopTaskCommand = new RelayCommand(_ => ExecuteStopTask(), _ => IsRunning);
            ClearLogCommand = new RelayCommand(_ => LogText = "");
        }

        private void SetAllReactions(bool state)
        {
            IsReactLike = state;
            IsReactLove = state;
            IsReactCare = state;
            IsReactHaha = state;
            IsReactWow = state;
            IsReactSad = state;
            IsReactAngry = state;
        }

        #region Save / Load UI Config
        public void SaveUIConfig()
        {
            try
            {
                var config = new Dictionary<string, object>
                {
                    { "PostIds", PostIds ?? "" },
                    { "IsReactLike", IsReactLike },
                    { "IsReactLove", IsReactLove },
                    { "IsReactCare", IsReactCare },
                    { "IsReactHaha", IsReactHaha },
                    { "IsReactWow", IsReactWow },
                    { "IsReactSad", IsReactSad },
                    { "IsReactAngry", IsReactAngry },
                    { "IsSequentialMode", IsSequentialMode },
                    { "IsRepeatMode", IsRepeatMode },
                    { "PostDelayMin", PostDelayMin },
                    { "PostDelayMax", PostDelayMax },
                    { "MaxThreads", MaxThreads },
                    { "IsStopOnCheckpoint", IsStopOnCheckpoint },
                    { "CheckpointStopCount", CheckpointStopCount },
                    { "IsResetDcom", IsResetDcom },
                    { "ResetDcomAfter", ResetDcomAfter }
                };
                string json = JsonSerializer.Serialize(config, new JsonSerializerOptions { WriteIndented = true });
                File.WriteAllText(_configFilePath, json);
            }
            catch { }
        }

        private void LoadUIConfig()
        {
            try
            {
                if (File.Exists(_configFilePath))
                {
                    string json = File.ReadAllText(_configFilePath);
                    var config = JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(json);
                    if (config != null)
                    {
                        if (config.TryGetValue("PostIds", out var v)) PostIds = v.GetString() ?? "";
                        if (config.TryGetValue("IsReactLike", out v)) IsReactLike = v.GetBoolean();
                        if (config.TryGetValue("IsReactLove", out v)) IsReactLove = v.GetBoolean();
                        if (config.TryGetValue("IsReactCare", out v)) IsReactCare = v.GetBoolean();
                        if (config.TryGetValue("IsReactHaha", out v)) IsReactHaha = v.GetBoolean();
                        if (config.TryGetValue("IsReactWow", out v)) IsReactWow = v.GetBoolean();
                        if (config.TryGetValue("IsReactSad", out v)) IsReactSad = v.GetBoolean();
                        if (config.TryGetValue("IsReactAngry", out v)) IsReactAngry = v.GetBoolean();

                        if (config.TryGetValue("IsSequentialMode", out v)) IsSequentialMode = v.GetBoolean();
                        if (config.TryGetValue("IsRepeatMode", out v)) IsRepeatMode = v.GetBoolean();
                        if (config.TryGetValue("PostDelayMin", out v)) PostDelayMin = v.GetInt32();
                        if (config.TryGetValue("PostDelayMax", out v)) PostDelayMax = v.GetInt32();

                        if (config.TryGetValue("MaxThreads", out v)) MaxThreads = v.GetInt32();
                        if (config.TryGetValue("IsStopOnCheckpoint", out v)) IsStopOnCheckpoint = v.GetBoolean();
                        if (config.TryGetValue("CheckpointStopCount", out v)) CheckpointStopCount = v.GetInt32();
                        if (config.TryGetValue("IsResetDcom", out v)) IsResetDcom = v.GetBoolean();
                        if (config.TryGetValue("ResetDcomAfter", out v)) ResetDcomAfter = v.GetInt32();
                    }
                }
            }
            catch { }
        }
        #endregion

        #region Demo Task Execution
        private List<string> GetSelectedReactions()
        {
            var list = new List<string>();
            if (IsReactLike) list.Add("Like 👍");
            if (IsReactLove) list.Add("Love ❤️");
            if (IsReactCare) list.Add("Care 🥰");
            if (IsReactHaha) list.Add("Haha 😆");
            if (IsReactWow) list.Add("Wow 😮");
            if (IsReactSad) list.Add("Sad 😢");
            if (IsReactAngry) list.Add("Angry 😡");
            return list;
        }

        private async void ExecuteStartTask()
        {
            var selectedAccs = TaskAccounts.Where(a => a.IsSelected).ToList();
            if (selectedAccs.Count == 0)
            {
                MessageBox.Show("Vui lòng chọn ít nhất 1 tài khoản để chạy!", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            var idList = (PostIds ?? "")
                .Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries)
                .Select(s => s.Trim())
                .Where(s => !string.IsNullOrEmpty(s))
                .ToList();

            if (idList.Count == 0)
            {
                MessageBox.Show("Vui lòng nhập danh sách ID bài viết cần like!", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            var reactions = GetSelectedReactions();
            if (reactions.Count == 0)
            {
                MessageBox.Show("Vui lòng tích chọn ít nhất 1 loại cảm xúc!", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            IsRunning = true;
            StatusText = "Đang chạy";
            _cts = new CancellationTokenSource();
            var token = _cts.Token;

            // Reset progress trên UI
            foreach (var acc in selectedAccs)
            {
                acc.Progress = IsSequentialMode ? $"0/{idList.Count}" : "0/0";
                acc.Status = "Sẵn sàng";
            }

            AppendLog("==================================================");
            AppendLog("🚀 BẮT ĐẦU TIẾN TRÌNH LIKE POST (DEMO SIMULATION)");
            AppendLog($"📋 Số lượng tài khoản: {selectedAccs.Count} | Tổng bài viết: {idList.Count} ID");
            AppendLog($"🎯 Cảm xúc được chọn: {string.Join(", ", reactions)}");
            AppendLog($"⚙️ Chế độ chạy: {(IsSequentialMode ? "Tuần tự (mỗi UID like hết các post rồi chuyển UID)" : "Lặp (mỗi UID like 1 post rồi xoay vòng đến khi hết ID post)")}");
            AppendLog($"⚡ Số luồng đồng thời: {MaxThreads}");
            if (IsStopOnCheckpoint)
            {
                AppendLog($"🛡 Tự động dừng khi gặp {CheckpointStopCount} tài khoản checkpoint.");
            }
            AppendLog("==================================================");

            try
            {
                await Task.Run(async () =>
                {
                    var rnd = new Random();

                    if (IsSequentialMode)
                    {
                        // CHẾ ĐỘ TUẦN TỰ: Mỗi UID like toàn bộ danh sách ID post rồi mới chuyển UID tiếp theo
                        for (int aIdx = 0; aIdx < selectedAccs.Count; aIdx++)
                        {
                            if (token.IsCancellationRequested) break;

                            var acc = selectedAccs[aIdx];
                            string uid = acc.Account?.Uid ?? $"Acc_{aIdx + 1}";
                            string name = acc.Account?.Name ?? uid;

                            Application.Current?.Dispatcher?.Invoke(() =>
                            {
                                acc.Status = "Đang chạy";
                            });

                            AppendLog($"[{uid}] 👤 [Tuần tự] Tài khoản '{name}' bắt đầu like {idList.Count} bài viết...");

                            int successCount = 0;
                            for (int pIdx = 0; pIdx < idList.Count; pIdx++)
                            {
                                if (token.IsCancellationRequested) break;

                                string postId = idList[pIdx];
                                string reaction = reactions[rnd.Next(reactions.Count)];

                                AppendLog($"[{uid}] 🔍 Đang mở bài viết ID: {postId}...");
                                int delaySec = rnd.Next(PostDelayMin, Math.Max(PostDelayMin, PostDelayMax) + 1);
                                await Task.Delay(delaySec * 1000, token);

                                if (token.IsCancellationRequested) break;

                                successCount++;
                                Application.Current?.Dispatcher?.Invoke(() =>
                                {
                                    acc.Progress = $"{successCount}/{idList.Count}";
                                });

                                AppendLog($"[{uid}] ✅ Đã thả {reaction} thành công vào bài viết {postId} ({successCount}/{idList.Count})");
                            }

                            Application.Current?.Dispatcher?.Invoke(() =>
                            {
                                acc.Status = "Hoàn thành";
                            });
                        }
                    }
                    else
                    {
                        // CHẾ ĐỘ LẶP: Mỗi UID like 1 post rồi đổi UID, lặp vòng đến khi hết ID post thì thôi
                        var accLikeCounts = new Dictionary<TaskAccount, int>();
                        foreach (var acc in selectedAccs) accLikeCounts[acc] = 0;

                        for (int pIdx = 0; pIdx < idList.Count; pIdx++)
                        {
                            if (token.IsCancellationRequested) break;

                            string postId = idList[pIdx];
                            // Chọn tài khoản luân phiên
                            var acc = selectedAccs[pIdx % selectedAccs.Count];
                            string uid = acc.Account?.Uid ?? $"Acc_{pIdx % selectedAccs.Count + 1}";
                            string reaction = reactions[rnd.Next(reactions.Count)];

                            Application.Current?.Dispatcher?.Invoke(() =>
                            {
                                acc.Status = "Đang chạy";
                            });

                            AppendLog($"[{uid}] 🔄 [Lặp - Bài {pIdx + 1}/{idList.Count}] Like bài viết ID: {postId}...");
                            await Task.Delay(1000, token);

                            if (token.IsCancellationRequested) break;

                            accLikeCounts[acc]++;
                            int currentCount = accLikeCounts[acc];
                            Application.Current?.Dispatcher?.Invoke(() =>
                            {
                                acc.Progress = $"{currentCount} post";
                            });

                            AppendLog($"[{uid}] ✅ Đã thả {reaction} vào bài viết: {postId} (Tổng nick này: {currentCount})");
                        }

                        foreach (var acc in selectedAccs)
                        {
                            Application.Current?.Dispatcher?.Invoke(() =>
                            {
                                acc.Status = "Hoàn thành";
                            });
                        }
                    }

                    if (!token.IsCancellationRequested)
                    {
                        AppendLog("🎉 [HOÀN TẤT] Tiến trình Like Post đã thực hiện xong!");
                    }
                }, token);

                StatusText = token.IsCancellationRequested ? "Đã dừng" : "Đã kết thúc";
            }
            catch (OperationCanceledException)
            {
                AppendLog("⚠️ Tiến trình đã bị dừng bởi người dùng.");
                StatusText = "Đã dừng";
            }
            catch (Exception ex)
            {
                AppendLog($"❌ Lỗi tiến trình: {ex.Message}");
                StatusText = "Đã dừng";
            }
            finally
            {
                IsRunning = false;
            }
        }

        private void ExecuteStopTask()
        {
            if (_cts != null && !_cts.IsCancellationRequested)
            {
                _cts.Cancel();
            }
            IsRunning = false;
            StatusText = "Đã dừng";
            AppendLog("⏹ Đã nhận lệnh dừng tiến trình!");
        }
        #endregion
    }
}

