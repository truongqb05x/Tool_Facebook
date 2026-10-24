using FPlusClone.Models;
using FPlusClone.Utils;
using FPlusClone.Views;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;
using System;
using System.Linq;
using System.Windows;

namespace FPlusClone.ViewModels
{
    public abstract class BaseTabViewModel : INotifyPropertyChanged
    {
        public ObservableCollection<TaskAccount> TaskAccounts { get; set; } = new ObservableCollection<TaskAccount>();

        public int SelectedAccountsCount => TaskAccounts.Count(a => a.IsSelected);

        /// <summary>
        /// Lấy danh sách chuỗi tài khoản đã chọn theo định dạng chuẩn gửi sang Python
        /// </summary>
        public List<string> GetSelectedAccountLines()
        {
            return ProcessHelper.BuildAccountLines(TaskAccounts.Where(t => t.IsSelected));
        }

        public bool IsAllSelected
        {
            get => TaskAccounts.Count > 0 && TaskAccounts.All(a => a.IsSelected);
            set
            {
                foreach (var acc in TaskAccounts)
                {
                    acc.IsSelected = value;
                }
                OnPropertyChanged();
            }
        }

        private bool _isRepeat;
        public bool IsRepeat
        {
            get => _isRepeat;
            set { if (_isRepeat != value) { _isRepeat = value; OnPropertyChanged(); } }
        }

        private int _repeatCount = 1;
        public int RepeatCount
        {
            get => _repeatCount;
            set { if (_repeatCount != value) { _repeatCount = value; OnPropertyChanged(); } }
        }

        private bool _actionBeforePost;
        public bool ActionBeforePost
        {
            get => _actionBeforePost;
            set { if (_actionBeforePost != value) { _actionBeforePost = value; OnPropertyChanged(); } }
        }

        public ActionConfig ConfigBeforePost { get; set; } = new ActionConfig();

        private bool _actionAfterPost;
        public bool ActionAfterPost
        {
            get => _actionAfterPost;
            set { if (_actionAfterPost != value) { _actionAfterPost = value; OnPropertyChanged(); } }
        }

        public ActionConfig ConfigAfterPost { get; set; } = new ActionConfig();

        public ICommand OpenSelectAccountCommand { get; }
        public ICommand RemoveAccountCommand { get; }
        public ICommand SelectAllCommand { get; }
        public ICommand OpenActionConfigCommand { get; }

        public BaseTabViewModel()
        {
            TaskAccounts.CollectionChanged += (s, e) =>
            {
                if (e.NewItems != null)
                {
                    foreach (TaskAccount item in e.NewItems)
                        item.PropertyChanged += Item_PropertyChanged;
                }
                if (e.OldItems != null)
                {
                    foreach (TaskAccount item in e.OldItems)
                        item.PropertyChanged -= Item_PropertyChanged;
                }
                OnPropertyChanged(nameof(SelectedAccountsCount));
                OnPropertyChanged(nameof(IsAllSelected));
            };

            OpenSelectAccountCommand = new RelayCommand(_ => OpenSelectAccountModal());
            OpenActionConfigCommand = new RelayCommand(obj => OpenActionConfigModal(obj as string));
            RemoveAccountCommand = new RelayCommand(obj =>
            {
                if (obj is TaskAccount acc)
                    TaskAccounts.Remove(acc);
                else
                {
                    var selected = TaskAccounts.Where(a => a.IsSelected).ToList();
                    foreach (var a in selected) TaskAccounts.Remove(a);
                }
            });

            SelectAllCommand = new RelayCommand(_ =>
            {
                bool allSelected = TaskAccounts.All(a => a.IsSelected);
                foreach (var acc in TaskAccounts) acc.IsSelected = !allSelected;
            });
        }

        private void Item_PropertyChanged(object sender, PropertyChangedEventArgs e)
        {
            if (e.PropertyName == nameof(TaskAccount.IsSelected))
            {
                OnPropertyChanged(nameof(SelectedAccountsCount));
                OnPropertyChanged(nameof(IsAllSelected));
            }
        }

        private void OpenSelectAccountModal()
        {
            var mainWindow = Application.Current.MainWindow;
            var mainViewModel = mainWindow?.DataContext as MainViewModel;
            if (mainViewModel == null) return;

            var window = new Views.SelectAccountWindow(mainViewModel.Accounts)
            {
                Owner = mainWindow
            };

            if (window.ShowDialog() == true)
            {
                var appSettings = SettingsViewModel.Load();
                var proxyLines = (appSettings.ProxyList ?? "")
                    .Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries)
                    .Where(l => !string.IsNullOrWhiteSpace(l))
                    .ToList();

                var existingCount = TaskAccounts.Count;
                foreach (var acc in window.SelectedAccountsResult)
                {
                    if (!TaskAccounts.Any(a => a.Account.Uid == acc.Uid))
                    {
                        var originalAcc = mainViewModel.Accounts.FirstOrDefault(a => a.Uid == acc.Uid) ?? acc;
                        string proxyLabel = "Direct";
                        if (appSettings.ProxyMethod == 1 && proxyLines.Count > 0)
                        {
                            int idx = existingCount % proxyLines.Count;
                            proxyLabel = proxyLines[idx];
                        }
                        else if (appSettings.ProxyMethod == 2 && !string.IsNullOrEmpty(appSettings.KiotProxyKey))
                        {
                            proxyLabel = $"KiotProxy ({appSettings.KiotProxyKey.Substring(0, Math.Min(8, appSettings.KiotProxyKey.Length))}...)";    
                        }
                        else
                        {
                            // ProxyMethod == 0 ("Không dùng" từ Settings):
                            // Dùng proxy sẵn có từ cột Proxy của account đó, nếu trống thì không gán proxy ("Direct")
                            proxyLabel = !string.IsNullOrWhiteSpace(originalAcc.Proxy) ? originalAcc.Proxy.Trim() : "Direct";
                        }
                        TaskAccounts.Add(new TaskAccount { Account = originalAcc, Proxy = proxyLabel, IsSelected = true });
                        existingCount++;
                    }
                }
            }
        }

        /// <summary>
        /// Làm mới proxy cho các tài khoản đang có trong TaskAccounts theo cấu hình Settings hiện tại.
        /// Nếu ProxyMethod == 0 ("Không dùng"): Dùng proxy sẵn có trong cột Proxy của từng tài khoản, nếu trống thì để "Direct".
        /// </summary>
        public void RefreshTaskAccountsProxy()
        {
            var appSettings = SettingsViewModel.Load();
            var proxyLines = (appSettings.ProxyList ?? "")
                .Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries)
                .Where(l => !string.IsNullOrWhiteSpace(l))
                .ToList();

            for (int i = 0; i < TaskAccounts.Count; i++)
            {
                var taskAcc = TaskAccounts[i];
                var acc = taskAcc.Account;
                if (acc == null) continue;

                if (appSettings.ProxyMethod == 1 && proxyLines.Count > 0)
                {
                    taskAcc.Proxy = proxyLines[i % proxyLines.Count];
                }
                else if (appSettings.ProxyMethod == 2 && !string.IsNullOrEmpty(appSettings.KiotProxyKey))
                {
                    taskAcc.Proxy = $"KiotProxy ({appSettings.KiotProxyKey.Substring(0, Math.Min(8, appSettings.KiotProxyKey.Length))}...)";
                }
                else
                {
                    // ProxyMethod == 0 ("Không dùng" từ Settings):
                    // Dùng proxy sẵn có từ cột Proxy của account đó, nếu trống thì không gán proxy ("Direct")
                    taskAcc.Proxy = !string.IsNullOrWhiteSpace(acc.Proxy) ? acc.Proxy.Trim() : "Direct";
                }
            }
        }

        private void OpenActionConfigModal(string type)
        {
            var config = type == "Before" ? ConfigBeforePost : ConfigAfterPost;
            var window = new Views.ActionConfigWindow(config)
            {
                Owner = Application.Current.MainWindow
            };

            if (window.ShowDialog() == true)
            {
                if (type == "Before") ConfigBeforePost = window.Config;
                else ConfigAfterPost = window.Config;
            }
        }

        /// <summary>
        /// Dừng tiến trình chạy Python và dọn dẹp Chrome/Chromedriver
        /// </summary>
        public void StopTaskProcess(System.Diagnostics.Process runningProcess)
        {
            FPlusClone.Utils.ProcessHelper.StopProcessAndChrome(runningProcess);
        }

        /// <summary>
        /// Xử lý dữ liệu đầu ra từ tiến trình Python: cập nhật Log, bắt trạng thái Live/Die và cập nhật tiến độ
        /// </summary>
        public void HandleProcessOutputData(string data, Action<string> appendLogAction, int targetTotal = 1)
        {
            if (string.IsNullOrEmpty(data)) return;

            Application.Current.Dispatcher.Invoke(() =>
            {
                if (data.Trim() == "UI_CLEAR_LOG")
                {
                    appendLogAction?.Invoke("UI_CLEAR_LOG");
                    return;
                }

                appendLogAction?.Invoke(data);

                HandleCommonSignals(data);

                // UI_STATUS|Die
                var matchDie = System.Text.RegularExpressions.Regex.Match(data, @"\[(.*?)\]\s*UI_STATUS\|Die");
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
                var matchLive = System.Text.RegularExpressions.Regex.Match(data, @"\[(.*?)\]\s*UI_STATUS\|Live");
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
                var progressMatch = System.Text.RegularExpressions.Regex.Match(data, @"\[(.*?)\]\s*UI_PROGRESS_SUCCESS");
                if (progressMatch.Success)
                {
                    string uidStr = progressMatch.Groups[1].Value.Trim();
                    var acc = TaskAccounts.FirstOrDefault(a => a.Account.Uid == uidStr);
                    if (acc != null)
                    {
                        var parts = (acc.Progress ?? "").Split('/');
                        if (parts.Length > 0 && int.TryParse(parts[0], out int currentSuccess))
                        {
                            int total = parts.Length > 1 && int.TryParse(parts[1], out int t) ? t : targetTotal;
                            acc.Progress = $"{currentSuccess + 1}/{total}";
                        }
                        else
                        {
                            acc.Progress = $"1/{targetTotal}";
                        }
                    }
                }
            });
        }

        /// <summary>
        /// Xử lý các tín hiệu dùng chung từ console của tiến trình Python (UI_LANGUAGE,...)
        /// </summary>
        public void HandleCommonSignals(string data)
        {
            if (string.IsNullOrEmpty(data)) return;

            var matchLang = System.Text.RegularExpressions.Regex.Match(data, @"\[(.*?)\]\s*UI_LANGUAGE\|(.*)");
            if (matchLang.Success)
            {
                string uidStr = matchLang.Groups[1].Value.Trim();
                string lang = matchLang.Groups[2].Value.Trim();
                var mainVm = Application.Current?.MainWindow?.DataContext as MainViewModel;
                mainVm?.UpdateAccountLanguage(uidStr, lang);
            }

            var matchNote = System.Text.RegularExpressions.Regex.Match(data, @"\[(.*?)\]\s*UI_NOTE\|(.*)");
            if (matchNote.Success)
            {
                string uidStr = matchNote.Groups[1].Value.Trim();
                string note = matchNote.Groups[2].Value.Trim();
                var mainVm = Application.Current?.MainWindow?.DataContext as MainViewModel;
                mainVm?.UpdateAccountNote(uidStr, note);
            }

            var matchLoginFail = System.Text.RegularExpressions.Regex.Match(data, @"\[(.*?)\]\s*UI_LOGIN_FAILED");
            if (matchLoginFail.Success)
            {
                string uidStr = matchLoginFail.Groups[1].Value.Trim();
                var mainVm = Application.Current?.MainWindow?.DataContext as MainViewModel;
                mainVm?.UpdateAccountNote(uidStr, "Login fail");
            }
        }

        public event PropertyChangedEventHandler PropertyChanged;
        protected void OnPropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
        }
    }
}

