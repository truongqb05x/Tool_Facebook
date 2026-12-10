using System;
using System.Collections;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Collections.Specialized;
using System.ComponentModel;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Windows.Data;
using System.Windows.Input;
using FPlusClone.Models;
using FPlusClone.Utils;
using FPlusClone.Views;

namespace FPlusClone.ViewModels
{
    public class MainViewModel : ViewModelBase
    {
        private ObservableCollection<FacebookAccount> _accounts = new ObservableCollection<FacebookAccount>();
        private bool _isBulkOperation = false;
        private bool _isBulkSelecting = false;  // suppress SelectedCount spam khi select all
        private bool _isUpdatingStatuses = false;
        private const string EmptyStatusFilterLabel = "(Trống)";
        private readonly string _filePath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "accounts.json");
        private readonly string _backupFilePath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "accounts_deleted_backup.json");

        public ObservableCollection<FolderStat> FolderStatistics { get; } = new ObservableCollection<FolderStat>();

        public ObservableCollection<FacebookAccount> Accounts
        {
            get => _accounts;
            set
            {
                var old = _accounts;
                if (SetProperty(ref _accounts, value))
                {
                    if (old != null) old.CollectionChanged -= OnAccountsCollectionChanged;
                    if (_accounts != null) 
                    {
                        _accounts.CollectionChanged += OnAccountsCollectionChanged;
                        foreach (var acc in _accounts) acc.PropertyChanged += Account_PropertyChanged;
                    }

                    ItemsView = new ListCollectionView(_accounts ?? new ObservableCollection<FacebookAccount>());
                    ItemsView.Filter = FilterAccounts;
                    OnPropertyChanged(nameof(ItemsView));
                    UpdateAvailableStatuses();
                }
            }
        }

        private void OnAccountsCollectionChanged(object sender, NotifyCollectionChangedEventArgs e)
        {
            if (e.NewItems != null)
            {
                foreach (FacebookAccount item in e.NewItems) 
                    item.PropertyChanged += Account_PropertyChanged;
            }
            if (e.OldItems != null)
            {
                foreach (FacebookAccount item in e.OldItems)
                    item.PropertyChanged -= Account_PropertyChanged;
            }
            
            if (!_isBulkOperation)
            {
                SaveAccounts();
                UpdateFolderStatistics();
                UpdateAvailableStatuses();
                OnPropertyChanged(nameof(SelectedCount));
                ItemsView?.Refresh();
            }
        }

        public ICollectionView ItemsView { get; private set; }
        public int SelectedCount => Accounts?.Count(a => a.IsSelected) ?? 0;

        // ChromeTabs: các tab con thuộc Chrome Manager
        public ObservableCollection<TabViewModel> ChromeTabs { get; set; }

        public ObservableCollection<string> Folders { get; set; }
        public ObservableCollection<string> Statuses { get; set; }

        private TabViewModel _selectedTab;
        public TabViewModel SelectedTab
        {
            get => _selectedTab;
            set
            {
                if (SetProperty(ref _selectedTab, value))
                {
                    OnPropertyChanged(nameof(IsAccountTabSelected));
                    OnPropertyChanged(nameof(IsChromeFunctionTabActive));
                    if (ChromeTabs != null)
                    {
                        foreach (var tab in ChromeTabs)
                        {
                            tab.IsSelected = (tab == value);
                        }
                    }
                }
            }
        }

        // True khi Chrome Manager đang active VÀ tab "Quản lí tài khoản Fb" đang được chọn
        public bool IsAccountTabSelected => IsChromeSelected && SelectedTab?.Header == "Quản lí tài khoản Fb";

        // True khi Chrome Manager đang active VÀ đang ở tab chức năng (không phải tab tài khoản)
        public bool IsChromeFunctionTabActive => IsChromeSelected && SelectedTab != null && SelectedTab.Header != "Quản lí tài khoản Fb";

        private bool _isHomeSelected = true;
        public bool IsHomeSelected { get => _isHomeSelected; set => SetProperty(ref _isHomeSelected, value); }

        private bool _isChromeSelected;
        public bool IsChromeSelected { get => _isChromeSelected; set => SetProperty(ref _isChromeSelected, value); }

        private bool _isTokenSelected;
        public bool IsTokenSelected { get => _isTokenSelected; set => SetProperty(ref _isTokenSelected, value); }

        private void ResetMainNav()
        {
            IsHomeSelected = false;
            IsChromeSelected = false;
            IsTokenSelected = false;
        }

        private bool _isDebugConsoleVisible;
        public bool IsDebugConsoleVisible { get => _isDebugConsoleVisible; set => SetProperty(ref _isDebugConsoleVisible, value); }
        public ObservableCollection<string> DebugLogs { get; set; }


        private string _selectedFolder = "All Folder";
        public string SelectedFolder { get => _selectedFolder; set { if (SetProperty(ref _selectedFolder, value)) ItemsView?.Refresh(); } }

        private string _selectedStatus = "All Status";
        public string SelectedStatus
        {
            get => _selectedStatus;
            set
            {
                string normalized = string.IsNullOrEmpty(value) ? "All Status" : value;
                if (SetProperty(ref _selectedStatus, normalized) && !_isUpdatingStatuses)
                {
                    ItemsView?.Refresh();
                }
            }
        }

        private string _searchText;
        public string SearchText { get => _searchText; set { if (SetProperty(ref _searchText, value)) ItemsView?.Refresh(); } }

        private bool _showAddFolderInput;
        public bool ShowAddFolderInput { get => _showAddFolderInput; set => SetProperty(ref _showAddFolderInput, value); }

        private string _newFolderName;
        public string NewFolderName { get => _newFolderName; set => SetProperty(ref _newFolderName, value); }

        private bool _isLoading;
        public bool IsLoading { get => _isLoading; set => SetProperty(ref _isLoading, value); }

        private int _progressCurrent;
        public int ProgressCurrent { get => _progressCurrent; set => SetProperty(ref _progressCurrent, value); }

        private int _progressTotal;
        public int ProgressTotal { get => _progressTotal; set => SetProperty(ref _progressTotal, value); }

        private string _progressMessage = "Đang xử lý...";
        public string ProgressMessage { get => _progressMessage; set => SetProperty(ref _progressMessage, value); }


        public ICommand SelectTabCommand { get; }
        public ICommand SearchCommand { get; }
        public ICommand SelectAllCommand { get; }
        public ICommand SelectErrorCommand { get; }
        public ICommand ToggleAddFolderCommand { get; }
        public ICommand ConfirmAddFolderCommand { get; }
        public ICommand ShowHomeCommand { get; }
        public ICommand ShowChromeCommand { get; }
        public ICommand ShowTokenCommand { get; }
        public ICommand ToggleDebugConsoleCommand { get; }
        public ICommand ShowImportAccountCommand { get; }
        public ICommand ToggleViewModeCommand { get; }
        public ICommand ImportFromFileCommand { get; }
        public ICommand DeleteFolderCommand { get; }
        public ICommand DeleteSelectedAccountsCommand { get; }
        public ICommand DeleteSelectedDataCommand { get; }
        public ICommand DeleteSelectedProfilesCommand { get; }
        public ICommand DeleteSelectedPermanentlyCommand { get; }
        public ICommand DeleteAllAccountsCommand { get; }
        public ICommand RestoreSelectedAccountsCommand { get; }
        public ICommand ShowCopyCustomCommand { get; }
        public ICommand CopyAccountsCommand { get; }
        public ICommand BulkEditCommand { get; }
        public ICommand ShowSettingsCommand { get; }
        public ICommand LoginChromeCommand { get; }
        public ICommand ViewInChromeCommand { get; }
        public ICommand LoginUserPassCommand { get; }
        public ICommand CancelProcessCommand { get; }

        private System.Diagnostics.Process _currentProcess;

        private bool _isShowingDeletedAccounts;
        public bool IsShowingDeletedAccounts
        {
            get => _isShowingDeletedAccounts;
            set
            {
                if (SetProperty(ref _isShowingDeletedAccounts, value))
                {
                    OnPropertyChanged(nameof(ViewModeButtonText));
                    LoadDataForCurrentView();
                }
            }
        }

        public string ViewModeButtonText => IsShowingDeletedAccounts ? "Tài khoản chính" : "Tài khoản đã xóa";

        private void LoadDataForCurrentView()
        {
            _isBulkOperation = true;
            try
            {
                if (IsShowingDeletedAccounts)
                {
                    if (File.Exists(_backupFilePath))
                    {
                        var raw = File.ReadAllText(_backupFilePath);
                        var records = JsonSerializer.Deserialize<List<DeletedAccountRecord>>(raw) ?? new List<DeletedAccountRecord>();
                        
                        var deletedAccs = new ObservableCollection<FacebookAccount>();
                        foreach (var r in records)
                        {
                            if (r.Account != null)
                            {
                                if (r.Account.Language == null) r.Account.Language = "";
                                deletedAccs.Add(r.Account);
                            }
                        }
                        foreach (var acc in deletedAccs) acc.IsSelected = false;
                        Accounts = deletedAccs;
                    }
                    else
                    {
                        Accounts = new ObservableCollection<FacebookAccount>();
                    }
                }
                else
                {
                    LoadAccounts(); 
                }
            }
            finally
            {
                _isBulkOperation = false;
                UpdateFolderStatistics();
                UpdateAvailableStatuses();
                OnPropertyChanged(nameof(SelectedCount));
            }
        }

        public MainViewModel()
        {
            _accounts = new ObservableCollection<FacebookAccount>();
            _accounts.CollectionChanged += OnAccountsCollectionChanged;
            ItemsView = new ListCollectionView(_accounts);
            ItemsView.Filter = FilterAccounts;

            Folders = new ObservableCollection<string>();
            // Khởi tạo sẵn tất cả các tab chức năng để hiển thị
            ChromeTabs = new ObservableCollection<TabViewModel>
            {
                new TabViewModel { Header = "Quản lí tài khoản Fb" },
                new TabViewModel { Header = "Comment like group" },
                new TabViewModel { Header = "Tham gia nhóm" },
                new TabViewModel { Header = "Nuôi tài khoản" },
                new TabViewModel { Header = "Change Info" }
            };

            Statuses = new ObservableCollection<string> { "All Status" };
            DebugLogs = new ObservableCollection<string>
            {
                $"[{DateTime.Now:HH:mm:ss}] Application started successfully.",
                $"[{DateTime.Now:HH:mm:ss}] Version 4.9.0.7 loaded.",
                $"[{DateTime.Now:HH:mm:ss}] User interface initialized."
            };



            ShowSettingsCommand = new RelayCommand(_ =>
            {
                var vm = new Views.SettingsViewModel();
                var win = new Views.SettingsWindow
                {
                    DataContext = vm,
                    Owner = System.Windows.Application.Current.MainWindow
                };
                vm.RequestClose += () =>
                {
                    try { win.DialogResult = vm.DialogResult; } catch { }
                    win.Close();
                };
                if (win.ShowDialog() == true)
                    Log($"System: Settings saved.");
            });

            LoginChromeCommand = new RelayCommand(obj =>
            {
                RunPythonScript("2", obj as IList);
            });

            ViewInChromeCommand = new RelayCommand(obj =>
            {
                string viewMode = "www";
                IList selectedList = null;

                if (obj is object[] values && values.Length > 0)
                {
                    if (values[0] is string modeStr)
                        viewMode = modeStr;
                    if (values.Length > 1)
                        selectedList = values[1] as IList;
                }
                else if (obj is IList list)
                {
                    selectedList = list;
                }

                RunPythonScript("6", selectedList, viewMode);
            });

            LoginUserPassCommand = new RelayCommand(obj =>
            {
                var selected = (obj as IList)?.Cast<FacebookAccount>().ToList() ?? new List<FacebookAccount>();
                if (selected.Count == 0)
                {
                    selected = Accounts.Where(a => a.IsSelected).ToList();
                    if (selected.Count == 0)
                    {
                        System.Windows.MessageBox.Show("Vui lòng chọn ít nhất một tài khoản.", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Information);
                        return;
                    }
                }

                var dialog = new Views.LoginUserPassWindow(selected.Count)
                {
                    Owner = System.Windows.Application.Current.MainWindow
                };

                if (dialog.ShowDialog() == true)
                {
                    int threads = dialog.Threads;
                    string mode = dialog.RunMode;
                    bool isResetDcom = dialog.IsResetDcom;
                    int resetDcomAfter = dialog.ResetDcomAfter;
                    RunLoginUserPass(selected, threads, mode, isResetDcom, resetDcomAfter);
                }
            });

            CancelProcessCommand = new RelayCommand(_ => StopCurrentProcess());

            SelectTabCommand = new RelayCommand(obj =>
            {
                if (obj is TabViewModel tab)
                {
                    SelectedTab = tab;
                    // Giữ IsChromeSelected = true khi chọn tab trong Chrome Manager
                    IsChromeSelected = true;
                    IsHomeSelected = false;
                    IsTokenSelected = false;
                    OnPropertyChanged(nameof(IsAccountTabSelected));
                }
            });

            SearchCommand = new RelayCommand(_ => ItemsView?.Refresh());

            SelectAllCommand = new RelayCommand(_ =>
            {
                // Snapshot để tránh race condition
                var snapshot = Accounts.ToList();
                _isBulkSelecting = true;

                System.Threading.Tasks.Task.Run(() =>
                {
                    // Background thread: set trực tiếp vào field, KHÔNG trigger WPF binding
                    foreach (var acc in snapshot)
                        acc.SetSelectedSilently(true);
                }).ContinueWith(_ =>
                {
                    // Quay lại UI thread: chỉ refresh 1 lần duy nhất
                    _isBulkSelecting = false;
                    ItemsView?.Refresh();                        // DataGrid re-read IsSelected từ data
                    OnPropertyChanged(nameof(SelectedCount));    // Cập nhật số đã chọn
                }, System.Threading.Tasks.TaskScheduler.FromCurrentSynchronizationContext());
            });

            SelectErrorCommand = new RelayCommand(_ =>
            {
                var snapshot = Accounts.ToList();
                _isBulkSelecting = true;

                System.Threading.Tasks.Task.Run(() =>
                {
                    foreach (var acc in snapshot)
                        acc.SetSelectedSilently(acc.Status != "Live");
                }).ContinueWith(_ =>
                {
                    _isBulkSelecting = false;
                    ItemsView?.Refresh();
                    OnPropertyChanged(nameof(SelectedCount));
                }, System.Threading.Tasks.TaskScheduler.FromCurrentSynchronizationContext());
            });


            ToggleAddFolderCommand = new RelayCommand(_ => ShowAddFolderInput = !ShowAddFolderInput);

            ConfirmAddFolderCommand = new RelayCommand(_ =>
            {
                if (!string.IsNullOrWhiteSpace(NewFolderName))
                {
                    string folder = NewFolderName.Trim();
                    if (!Folders.Contains(folder))
                    {
                        Folders.Add(folder);
                        SelectedFolder = folder;
                        UpdateFolderStatistics();
                        Log($"System: New folder '{folder}' created.");
                    }
                    NewFolderName = string.Empty;
                    ShowAddFolderInput = false;
                }
            });

            DeleteFolderCommand = new RelayCommand(_ =>
            {
                if (SelectedFolder != "All Folder" && Folders.Contains(SelectedFolder))
                {
                    var result = System.Windows.MessageBox.Show(
                        $"Bạn có chắc chắn muốn xóa thư mục '{SelectedFolder}' không?\n(Tài khoản trong thư mục này sẽ được chuyển về 'default')",
                        "Xác nhận xóa thư mục",
                        System.Windows.MessageBoxButton.YesNo,
                        System.Windows.MessageBoxImage.Warning);

                    if (result == System.Windows.MessageBoxResult.Yes)
                    {
                        string folderToDelete = SelectedFolder;
                        foreach (var acc in Accounts.Where(a => a.Folder == folderToDelete)) { acc.Folder = "default"; }
                        Folders.Remove(folderToDelete);
                        SelectedFolder = "All Folder";
                        SaveAccounts();
                        UpdateFolderStatistics();
                        Log($"System: Folder '{folderToDelete}' deleted. Accounts moved to 'default'.");
                    }
                }
            });

            DeleteSelectedAccountsCommand = new RelayCommand(obj =>
            {
                var itemsToRemove = GetSelectedAccountsFromParam(obj);
                if (itemsToRemove.Count == 0) return;

                string confirmMsg = IsShowingDeletedAccounts
                    ? $"Bạn có chắc chắn muốn xóa vĩnh viễn {itemsToRemove.Count} tài khoản đã chọn (bao gồm profile Chrome) khỏi 'Tài khoản đã xóa' không?"
                    : $"Bạn có chắc chắn muốn xóa {itemsToRemove.Count} tài khoản đã chọn (xóa profile Chrome và chuyển tài khoản vào 'Tài khoản đã xóa') không?";

                var result = System.Windows.MessageBox.Show(
                    confirmMsg,
                    "Xác nhận xóa tài khoản & profile",
                    System.Windows.MessageBoxButton.YesNo,
                    System.Windows.MessageBoxImage.Question);

                if (result == System.Windows.MessageBoxResult.Yes)
                {
                    ExecuteBulkDeleteAccounts(
                        itemsToRemove,
                        deleteProfiles: true,
                        backupToDeleted: !IsShowingDeletedAccounts,
                        backupReason: "Xóa chọn",
                        progressMessage: "Đang xóa tài khoản & profile...",
                        logLabel: $"Deleted {itemsToRemove.Count} account(s) & profile(s)");
                }
            });

            DeleteSelectedDataCommand = new RelayCommand(obj =>
            {
                var itemsToRemove = GetSelectedAccountsFromParam(obj);
                if (itemsToRemove.Count == 0) return;

                string confirmMsg = IsShowingDeletedAccounts
                    ? $"Bạn có chắc chắn muốn xóa dữ liệu {itemsToRemove.Count} tài khoản đã chọn khỏi 'Tài khoản đã xóa' (giữ nguyên profile Chrome) không?"
                    : $"Bạn có chắc chắn muốn xóa dữ liệu {itemsToRemove.Count} tài khoản đã chọn (giữ nguyên thư mục profile Chrome và chuyển tài khoản vào 'Tài khoản đã xóa') không?";

                var result = System.Windows.MessageBox.Show(
                    confirmMsg,
                    "Xác nhận xóa dữ liệu",
                    System.Windows.MessageBoxButton.YesNo,
                    System.Windows.MessageBoxImage.Question);

                if (result == System.Windows.MessageBoxResult.Yes)
                {
                    ExecuteBulkDeleteAccounts(
                        itemsToRemove,
                        deleteProfiles: false,
                        backupToDeleted: !IsShowingDeletedAccounts,
                        backupReason: "Xóa dữ liệu",
                        progressMessage: "Đang xóa dữ liệu tài khoản...",
                        logLabel: $"Deleted data for {itemsToRemove.Count} account(s) (kept profiles)");
                }
            });

            DeleteSelectedProfilesCommand = new RelayCommand(obj =>
            {
                var items = GetSelectedAccountsFromParam(obj);
                if (items.Count == 0) return;

                var result = System.Windows.MessageBox.Show(
                    $"Bạn có chắc chắn muốn xóa profile của {items.Count} tài khoản đã chọn không?",
                    "Xác nhận xóa profile",
                    System.Windows.MessageBoxButton.YesNo,
                    System.Windows.MessageBoxImage.Question);

                if (result == System.Windows.MessageBoxResult.Yes)
                {
                    _isBulkOperation = true;
                    IsLoading = true;
                    ProgressMessage = "Đang xóa profile...";
                    ProgressTotal = items.Count;
                    ProgressCurrent = 0;

                    System.Threading.Tasks.Task.Run(() =>
                    {
                        int deletedCount = 0;
                        try
                        {
                            var candidateDirs = GetProfileCandidateDirs();
                            for (int i = 0; i < items.Count; i++)
                            {
                                var acc = items[i];
                                bool deleted = DeleteAccountProfiles(acc, candidateDirs);
                                if (deleted) deletedCount++;

                                System.Windows.Application.Current.Dispatcher.Invoke(() =>
                                {
                                    acc.Status = deleted ? "Đã xóa profile" : "Không có profile";
                                    ProgressCurrent = i + 1;
                                });

                                if (items.Count < 100) System.Threading.Thread.Sleep(5);
                            }
                        }
                        finally
                        {
                            System.Windows.Application.Current.Dispatcher.Invoke(() =>
                            {
                                _isBulkOperation = false;
                                IsLoading = false;
                                SaveAccounts();
                                UpdateAvailableStatuses();
                                ItemsView?.Refresh();
                                Log($"System: Deleted {deletedCount} profiles for {items.Count} accounts.");
                            });
                        }
                    });
                }
            });

            DeleteSelectedPermanentlyCommand = new RelayCommand(obj =>
            {
                var itemsToRemove = GetSelectedAccountsFromParam(obj);
                if (itemsToRemove.Count == 0) return;

                var result = System.Windows.MessageBox.Show(
                    $"CẢNH BÁO: Bạn sắp xóa VĨNH VIỄN {itemsToRemove.Count} tài khoản đã chọn (xóa cả dữ liệu lẫn profile Chrome và KHÔNG lưu vào mục 'Tài khoản đã xóa').\n\nHành động này không thể khôi phục. Bạn có chắc chắn muốn tiếp tục không?",
                    "Xác nhận xóa vĩnh viễn",
                    System.Windows.MessageBoxButton.YesNo,
                    System.Windows.MessageBoxImage.Warning,
                    System.Windows.MessageBoxResult.No);

                if (result == System.Windows.MessageBoxResult.Yes)
                {
                    ExecuteBulkDeleteAccounts(
                        itemsToRemove,
                        deleteProfiles: true,
                        backupToDeleted: false,
                        backupReason: null,
                        progressMessage: "Đang xóa vĩnh viễn tài khoản...",
                        logLabel: $"Permanently deleted {itemsToRemove.Count} account(s) & profile(s) (no backup)");
                }
            });

            DeleteAllAccountsCommand = new RelayCommand(_ =>
            {
                bool isAllFolder = SelectedFolder == "All Folder" || string.IsNullOrEmpty(SelectedFolder);
                var accountsToDelete = isAllFolder
                    ? Accounts.ToList()
                    : Accounts.Where(a => a.Folder == SelectedFolder).ToList();

                if (accountsToDelete.Count == 0) return;

                string warningMsg = IsShowingDeletedAccounts
                    ? (isAllFolder
                        ? $"Bạn sắp xóa VĨNH VIỄN {accountsToDelete.Count} tài khoản đã xóa trên tất cả folder.\n\nSau khi xóa, dữ liệu sẽ không thể khôi phục."
                        : $"Bạn sắp xóa VĨNH VIỄN {accountsToDelete.Count} tài khoản đã xóa trong folder:\n\n   📁 {SelectedFolder}\n\nSau khi xóa, dữ liệu sẽ không thể khôi phục.")
                    : (isAllFolder
                        ? $"Bạn sắp xóa TOÀN BỘ {accountsToDelete.Count} tài khoản trên tất cả folder.\n\nCác tài khoản sẽ được chuyển vào mục 'Tài khoản đã xóa' và cập nhật ghi chú theo folder trước khi xóa."
                        : $"Bạn sắp xóa tất cả {accountsToDelete.Count} tài khoản trong folder:\n\n   📁 {SelectedFolder}\n\nCác tài khoản sẽ được chuyển vào mục 'Tài khoản đã xóa' và cập nhật ghi chú là '{SelectedFolder}'.");

                var dialog = new Views.DangerConfirmDialog(warningMsg, System.Windows.Application.Current.MainWindow);
                dialog.ShowDialog();

                if (dialog.Confirmed)
                {
                    _isBulkOperation = true;
                    try
                    {
                        if (!IsShowingDeletedAccounts)
                        {
                            BackupDeletedAccounts(accountsToDelete, isAllFolder ? "Xóa tất cả" : $"Xóa folder '{SelectedFolder}'");
                        }
                        var candidateDirs = GetProfileCandidateDirs();

                        foreach (var acc in accountsToDelete)
                        {
                            DeleteAccountProfiles(acc, candidateDirs);
                            Accounts.Remove(acc);
                        }
                    }
                    finally
                    {
                        _isBulkOperation = false;
                    }
                    SaveAccounts();
                    UpdateFolderStatistics();
                    UpdateAvailableStatuses();
                    OnPropertyChanged(nameof(SelectedCount));
                    ItemsView?.Refresh();
                    Log(isAllFolder
                        ? "System: Deleted all accounts."
                        : $"System: Deleted all accounts in folder '{SelectedFolder}'.");
                }
            });

            RestoreSelectedAccountsCommand = new RelayCommand(obj =>
            {
                var accountsToRestore = (obj as IList)?.Cast<FacebookAccount>().Distinct().ToList();
                if (accountsToRestore == null || accountsToRestore.Count == 0)
                {
                    accountsToRestore = Accounts.Where(a => a.IsSelected).ToList();
                    if (accountsToRestore.Count == 0)
                    {
                        System.Windows.MessageBox.Show("Vui lòng chọn ít nhất một tài khoản để khôi phục.", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Information);
                        return;
                    }
                }

                var confirm = System.Windows.MessageBox.Show(
                    $"Bạn có chắc chắn muốn khôi phục {accountsToRestore.Count} tài khoản đã chọn về danh sách chính không?",
                    "Xác nhận khôi phục",
                    System.Windows.MessageBoxButton.YesNo,
                    System.Windows.MessageBoxImage.Question);

                if (confirm != System.Windows.MessageBoxResult.Yes) return;

                try
                {
                    // 1. Nạp danh sách chính hiện tại từ accounts.json
                    AppDataState mainState = null;
                    if (File.Exists(_filePath))
                    {
                        try
                        {
                            mainState = JsonSerializer.Deserialize<AppDataState>(File.ReadAllText(_filePath));
                        }
                        catch { }
                    }
                    if (mainState == null) mainState = new AppDataState();
                    if (mainState.Accounts == null) mainState.Accounts = new ObservableCollection<FacebookAccount>();
                    if (mainState.Folders == null) mainState.Folders = new ObservableCollection<string> { "All Folder", "default" };

                    // 2. Chuyển các tài khoản vào mainState, giữ nguyên Folder và dữ liệu
                    foreach (var acc in accountsToRestore)
                    {
                        acc.IsSelected = false;
                        if (string.IsNullOrWhiteSpace(acc.Folder))
                            acc.Folder = "default";

                        // Đảm bảo folder của tài khoản tồn tại trong Folders
                        if (!mainState.Folders.Contains(acc.Folder) && acc.Folder != "All Folder")
                        {
                            mainState.Folders.Add(acc.Folder);
                        }

                        // Nếu tài khoản đã tồn tại trong accounts.json thì cập nhật thông tin
                        var existing = mainState.Accounts.FirstOrDefault(a => 
                            (!string.IsNullOrEmpty(a.Uid) && a.Uid == acc.Uid) ||
                            (!string.IsNullOrEmpty(a.UserName) && a.UserName == acc.UserName));

                        if (existing != null)
                        {
                            UpdateAccountData(existing, acc);
                            existing.Folder = acc.Folder;
                        }
                        else
                        {
                            acc.Index = mainState.Accounts.Count + 1;
                            mainState.Accounts.Add(acc);
                        }
                    }

                    // 3. Ghi lại accounts.json
                    File.WriteAllText(_filePath, JsonSerializer.Serialize(mainState, new JsonSerializerOptions { WriteIndented = true }));

                    // 4. Xóa các tài khoản được khôi phục khỏi file accounts_deleted_backup.json
                    if (File.Exists(_backupFilePath))
                    {
                        try
                        {
                            var raw = File.ReadAllText(_backupFilePath);
                            var records = JsonSerializer.Deserialize<List<DeletedAccountRecord>>(raw) ?? new List<DeletedAccountRecord>();
                            var uidsToRestore = new HashSet<string>(accountsToRestore.Select(a => a.Uid).Where(u => !string.IsNullOrEmpty(u)));
                            var userNamesToRestore = new HashSet<string>(accountsToRestore.Select(a => a.UserName).Where(u => !string.IsNullOrEmpty(u)));

                            records.RemoveAll(r => (r.Account != null && (uidsToRestore.Contains(r.Account.Uid) || userNamesToRestore.Contains(r.Account.UserName))));

                            File.WriteAllText(_backupFilePath, JsonSerializer.Serialize(records, new JsonSerializerOptions { WriteIndented = true }));
                        }
                        catch (Exception ex)
                        {
                            Log($"Lỗi cập nhật backup: {ex.Message}");
                        }
                    }

                    Log($"System: Đã khôi phục thành công {accountsToRestore.Count} tài khoản về danh sách chính.");

                    // 5. Chuyển chế độ xem về tab tài khoản chính
                    IsShowingDeletedAccounts = false;

                    System.Windows.MessageBox.Show(
                        $"Đã khôi phục thành công {accountsToRestore.Count} tài khoản và chuyển về danh sách chính.",
                        "Khôi phục thành công",
                        System.Windows.MessageBoxButton.OK,
                        System.Windows.MessageBoxImage.Information);
                }
                catch (Exception ex)
                {
                    Log($"Lỗi khi khôi phục tài khoản: {ex.Message}");
                    System.Windows.MessageBox.Show($"Có lỗi xảy ra khi khôi phục: {ex.Message}", "Lỗi", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Error);
                }
            });

            ShowCopyCustomCommand = new RelayCommand(obj =>
            {
                if (obj is IList selectedList)
                {
                    var selected = selectedList.Cast<FacebookAccount>().ToList();
                    if (selected.Count == 0) return;
                    new Views.CopyCustomWindow(new CopyCustomViewModel(selected)) { Owner = System.Windows.Application.Current.MainWindow }.ShowDialog();
                }
            });

            CopyAccountsCommand = new RelayCommand(obj =>
            {
                if (obj is object[] parameters && parameters.Length == 2)
                {
                    string format = parameters[0] as string;
                    var selected = (parameters[1] as IList)?.Cast<FacebookAccount>().ToList();
                    if (selected == null || selected.Count == 0 || string.IsNullOrEmpty(format)) return;
                    var sb = new StringBuilder();
                    foreach (var acc in selected) sb.AppendLine(FormatAccountSimple(acc, format));
                    System.Windows.Clipboard.SetText(sb.ToString());
                    Log($"System: Copied {selected.Count} accounts in format '{format}'.");
                }
            });

            BulkEditCommand = new RelayCommand(param => BulkEdit(param));


            ShowImportAccountCommand = new RelayCommand(_ =>
            {
                var vm = new ImportAccountViewModel();
                vm.AccountsImported += (newAccounts) => MergeAccounts(newAccounts.ToList());
                new Views.ImportAccountWindow(vm) { Owner = System.Windows.Application.Current.MainWindow }.ShowDialog();
            });

            ToggleViewModeCommand = new RelayCommand(_ =>
            {
                IsShowingDeletedAccounts = !IsShowingDeletedAccounts;
            });

            ImportFromFileCommand = new RelayCommand(_ =>
            {
                var dialog = new Microsoft.Win32.OpenFileDialog { Filter = "Text files (*.txt)|*.txt|All files (*.*)|*.*" };
                if (dialog.ShowDialog() == true)
                {
                    try
                    {
                        string content = File.ReadAllText(dialog.FileName);
                        var vm = new ImportAccountViewModel { RawData = content };
                        vm.AccountsImported += (newAccounts) => {
                            MergeAccounts(newAccounts.ToList());
                            Log($"System: Imported from file '{Path.GetFileName(dialog.FileName)}'.");
                        };
                        new Views.ImportAccountWindow(vm) { Owner = System.Windows.Application.Current.MainWindow }.ShowDialog();
                    }
                    catch (Exception ex) { Log($"Error: {ex.Message}"); }
                }
            });

            ShowHomeCommand = new RelayCommand(_ =>
            {
                ResetMainNav();
                IsHomeSelected = true;
                SelectedTab = null;
            });
            ShowChromeCommand = new RelayCommand(_ =>
            {
                ResetMainNav();
                IsChromeSelected = true;
                // Tự động chọn tab đầu tiên trong ChromeTabs (Quản lí tài khoản Fb)
                if (ChromeTabs != null && ChromeTabs.Count > 0)
                {
                    SelectedTab = ChromeTabs[0];
                    foreach (var t in ChromeTabs) t.IsSelected = (t == SelectedTab);
                }
                OnPropertyChanged(nameof(IsAccountTabSelected));
            });
            ShowTokenCommand = new RelayCommand(_ =>
            {
                ResetMainNav();
                IsTokenSelected = true;
                SelectedTab = null;
            });
            ToggleDebugConsoleCommand = new RelayCommand(_ => { IsDebugConsoleVisible = !IsDebugConsoleVisible; });

            LoadAccounts();
            if (Folders == null || Folders.Count == 0)
            {
                Folders = new ObservableCollection<string> { "All Folder", "dethiocphan", "default" };
                SaveAccounts();
            }
            Folders.CollectionChanged += (s, e) => SaveAccounts();
        }

        private void Log(string message)
        {
            DebugLogs.Insert(0, $"[{DateTime.Now:HH:mm:ss}] {message}");
            if (DebugLogs.Count > 100) DebugLogs.RemoveAt(100);
        }

        private bool FilterAccounts(object obj)
        {
            if (obj is FacebookAccount acc)
            {
                bool folderMatch = SelectedFolder == "All Folder" || acc.Folder == SelectedFolder;
                bool statusMatch = SelectedStatus == "All Status"
                    || string.IsNullOrEmpty(SelectedStatus)
                    || (SelectedStatus == EmptyStatusFilterLabel
                        ? string.IsNullOrWhiteSpace(acc.Status)
                        : string.Equals(acc.Status?.Trim(), SelectedStatus, StringComparison.OrdinalIgnoreCase));
                if (string.IsNullOrEmpty(SearchText)) return folderMatch && statusMatch;
                var terms = SearchText.Split(new[] { '\r', '\n', ',', ' ', '\t' }, StringSplitOptions.RemoveEmptyEntries).Select(t => t.Trim().ToLower());
                bool textMatch = false;
                foreach (var term in terms)
                {
                    if ((acc.Uid?.ToLower().Contains(term) ?? false) || (acc.UserName?.ToLower().Contains(term) ?? false) || (acc.Status?.ToLower().Contains(term) ?? false) || (acc.Language?.ToLower().Contains(term) ?? false) || (acc.Note?.ToLower().Contains(term) ?? false))
                    {
                        textMatch = true; break;
                    }
                }
                return folderMatch && statusMatch && (terms.Any() ? textMatch : true);
            }
            return false;
        }

        private void Account_PropertyChanged(object sender, PropertyChangedEventArgs e)
        {
            if (e.PropertyName == nameof(FacebookAccount.IsSelected))
            {
                // Bỏ qua khi đang bulk select — sẽ fire 1 lần sau khi xong
                if (!_isBulkSelecting) OnPropertyChanged(nameof(SelectedCount));
            }
            else if (!_isBulkOperation)
            {
                SaveAccounts();
                if (e.PropertyName == nameof(FacebookAccount.Folder)) UpdateFolderStatistics();
                else if (e.PropertyName == nameof(FacebookAccount.Status))
                {
                    UpdateAvailableStatuses();
                    ItemsView?.Refresh();
                }
            }
        }

        private void UpdateAvailableStatuses()
        {
            if (_isBulkOperation || Accounts == null || Statuses == null) return;

            var distinct = Accounts
                .Select(a => a.Status?.Trim())
                .Where(s => !string.IsNullOrEmpty(s))
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .OrderBy(s => s, StringComparer.OrdinalIgnoreCase)
                .ToList();

            bool hasEmptyStatus = Accounts.Any(a => string.IsNullOrWhiteSpace(a.Status));

            var nextStatuses = new List<string> { "All Status" };
            nextStatuses.AddRange(distinct);
            if (hasEmptyStatus)
            {
                nextStatuses.Add(EmptyStatusFilterLabel);
            }

            void SyncOnUiThread()
            {
                if (Statuses.SequenceEqual(nextStatuses)) return;

                string prevSelected = SelectedStatus ?? "All Status";
                _isUpdatingStatuses = true;
                try
                {
                    Statuses.Clear();
                    foreach (var status in nextStatuses)
                    {
                        Statuses.Add(status);
                    }
                }
                finally
                {
                    _isUpdatingStatuses = false;
                }

                string matchedSelection = nextStatuses.FirstOrDefault(s =>
                    string.Equals(s, prevSelected, StringComparison.OrdinalIgnoreCase));
                SelectedStatus = matchedSelection ?? "All Status";
            }

            var dispatcher = System.Windows.Application.Current?.Dispatcher;
            if (dispatcher != null && !dispatcher.CheckAccess())
            {
                dispatcher.Invoke(SyncOnUiThread);
            }
            else
            {
                SyncOnUiThread();
            }
        }

        private void UpdateFolderStatistics()
        {
            if (_isBulkOperation || Accounts == null || Folders == null) return;
            var counts = Accounts.GroupBy(a => a.Folder ?? "default").ToDictionary(g => g.Key, g => g.Count());
            var stats = Folders.Where(f => f != "All Folder").Select(f => new FolderStat { Name = f, Count = counts.ContainsKey(f) ? counts[f] : 0 }).OrderBy(s => s.Name).ToList();
            System.Windows.Application.Current.Dispatcher.Invoke(() => {
                FolderStatistics.Clear();
                foreach (var stat in stats) FolderStatistics.Add(stat);
            });
        }

        private void SaveAccounts()
        {
            if (_isBulkOperation) return;
            try
            {
                if (IsShowingDeletedAccounts)
                {
                    if (File.Exists(_backupFilePath))
                    {
                        var raw = File.ReadAllText(_backupFilePath);
                        var existingRecords = JsonSerializer.Deserialize<List<DeletedAccountRecord>>(raw) ?? new List<DeletedAccountRecord>();
                        
                        var recordsToKeep = new List<DeletedAccountRecord>();
                        foreach (var acc in Accounts)
                        {
                            var existing = existingRecords.FirstOrDefault(r =>
                                r.Account != null && (
                                    (!string.IsNullOrEmpty(acc.Uid) && r.Account.Uid == acc.Uid) ||
                                    (!string.IsNullOrEmpty(acc.UserName) && r.Account.UserName == acc.UserName)
                                ));
                            if (existing != null)
                            {
                                existing.Account = acc;
                                recordsToKeep.Add(existing);
                            }
                            else
                            {
                                recordsToKeep.Add(new DeletedAccountRecord { Account = acc, DeletedAt = DateTime.Now, Reason = "Edited" });
                            }
                        }
                        File.WriteAllText(_backupFilePath, JsonSerializer.Serialize(recordsToKeep, new JsonSerializerOptions { WriteIndented = true }));
                    }
                }
                else
                {
                    var state = new AppDataState { Accounts = Accounts, Folders = Folders };
                    File.WriteAllText(_filePath, JsonSerializer.Serialize(state, new JsonSerializerOptions { WriteIndented = true }));
                }
            }
            catch (Exception ex) { Log($"Error saving data: {ex.Message}"); }
        }

        /// <summary>
        /// Cập nhật Note của tài khoản theo UID và lưu file.
        /// Nếu Note đã có nội dung thì append, không ghi đè.
        /// </summary>
        public void UpdateAccountNote(string uid, string noteText)
        {
            if (System.Windows.Application.Current?.Dispatcher?.CheckAccess() == false)
            {
                System.Windows.Application.Current.Dispatcher.Invoke(() => UpdateAccountNote(uid, noteText));
                return;
            }
            var acc = Accounts.FirstOrDefault(a => a.Uid == uid || a.UserName == uid);
            if (acc == null) return;
            var timestamp = System.DateTime.Now.ToString("dd/MM/yy HH:mm");
            var newEntry = $"[{timestamp}] {noteText}";
            acc.Note = string.IsNullOrWhiteSpace(acc.Note)
                ? newEntry
                : acc.Note + " | " + newEntry;
            SaveAccounts();
            ItemsView?.Refresh();
        }

        /// <summary>
        /// Cập nhật Status của tài khoản theo UID và lưu file.
        /// </summary>
        public void UpdateAccountStatus(string uid, string statusText)
        {
            var dispatcher = System.Windows.Application.Current?.Dispatcher;
            if (dispatcher != null && !dispatcher.CheckAccess())
            {
                dispatcher.Invoke(() => UpdateAccountStatus(uid, statusText));
                return;
            }
            var acc = Accounts.FirstOrDefault(a => a.Uid == uid || a.UserName == uid);
            if (acc == null) return;
            acc.Status = statusText;
            UpdateAvailableStatuses();
            SaveAccounts();
            ItemsView?.Refresh();
        }

        /// <summary>
        /// Cập nhật 2FA của tài khoản theo UID và lưu file.
        /// </summary>
        public void UpdateAccount2FA(string uid, string secret)
        {
            var acc = Accounts.FirstOrDefault(a => a.Uid == uid);
            if (acc == null) return;
            acc.TwoFA = secret;
            SaveAccounts();
        }

        /// <summary>
        /// Cập nhật Ngôn ngữ của tài khoản theo UID và lưu file.
        /// </summary>
        public void UpdateAccountLanguage(string uid, string languageText)
        {
            var acc = Accounts.FirstOrDefault(a => a.Uid == uid);
            if (acc == null) return;
            acc.Language = languageText ?? "";
            ItemsView?.Refresh();
            SaveAccounts();
        }



        private List<FacebookAccount> GetSelectedAccountsFromParam(object obj)
        {
            var selected = (obj as IList)?.Cast<FacebookAccount>().Distinct().ToList();
            if (selected != null && selected.Count > 0) return selected;
            return Accounts?.Where(a => a.IsSelected).ToList() ?? new List<FacebookAccount>();
        }

        private HashSet<string> GetProfileCandidateDirs()
        {
            var settings = Views.SettingsViewModel.Load();
            string profilePath = settings?.ProfilePath ?? "";

            var candidateDirs = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            if (!string.IsNullOrEmpty(profilePath)) candidateDirs.Add(profilePath);
            candidateDirs.Add(System.IO.Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "profiles"));
            candidateDirs.Add(System.IO.Path.Combine(System.IO.Directory.GetCurrentDirectory(), "profiles"));
            return candidateDirs;
        }

        private bool DeleteAccountProfiles(FacebookAccount acc, HashSet<string> candidateDirs)
        {
            string targetId = !string.IsNullOrEmpty(acc?.Uid) ? acc.Uid : acc?.UserName;
            if (string.IsNullOrEmpty(targetId)) return false;

            bool deleted = false;
            foreach (var dir in candidateDirs)
            {
                if (!System.IO.Directory.Exists(dir)) continue;
                string accProfile = System.IO.Path.Combine(dir, targetId);
                if (System.IO.Directory.Exists(accProfile))
                {
                    try
                    {
                        System.IO.Directory.Delete(accProfile, true);
                        deleted = true;
                    }
                    catch { }
                }
            }
            return deleted;
        }

        private void ExecuteBulkDeleteAccounts(
            List<FacebookAccount> itemsToRemove,
            bool deleteProfiles,
            bool backupToDeleted,
            string backupReason,
            string progressMessage,
            string logLabel)
        {
            if (itemsToRemove == null || itemsToRemove.Count == 0) return;

            _isBulkOperation = true;
            if (backupToDeleted)
            {
                BackupDeletedAccounts(itemsToRemove, backupReason ?? "Xóa chọn");
            }
            IsLoading = true;
            ProgressMessage = progressMessage;
            ProgressTotal = itemsToRemove.Count;
            ProgressCurrent = 0;

            System.Threading.Tasks.Task.Run(() =>
            {
                try
                {
                    var candidateDirs = deleteProfiles ? GetProfileCandidateDirs() : null;
                    for (int i = 0; i < itemsToRemove.Count; i++)
                    {
                        var acc = itemsToRemove[i];
                        if (deleteProfiles && candidateDirs != null)
                        {
                            DeleteAccountProfiles(acc, candidateDirs);
                        }

                        System.Windows.Application.Current.Dispatcher.Invoke(() =>
                        {
                            Accounts.Remove(acc);
                            ProgressCurrent = i + 1;
                        });
                        if (itemsToRemove.Count < 100) System.Threading.Thread.Sleep(5);
                    }
                }
                finally
                {
                    System.Windows.Application.Current.Dispatcher.Invoke(() =>
                    {
                        _isBulkOperation = false;
                        IsLoading = false;
                        SaveAccounts();
                        UpdateFolderStatistics();
                        UpdateAvailableStatuses();
                        OnPropertyChanged(nameof(SelectedCount));
                        ItemsView?.Refresh();
                        Log($"System: {logLabel}.");
                    });
                }
            });
        }

        /// <summary>
        /// Lưu danh sách tài khoản bị xóa vào file backup riêng (append, không ghi đè).
        /// Mỗi bản ghi kèm thời điểm xóa và lý do để dễ khôi phục.
        /// </summary>
        private void BackupDeletedAccounts(List<FacebookAccount> accounts, string reason)
        {
            if (accounts == null || accounts.Count == 0) return;
            try
            {
                // Đọc dữ liệu cũ nếu file đã tồn tại
                var existingRecords = new List<DeletedAccountRecord>();
                if (File.Exists(_backupFilePath))
                {
                    try
                    {
                        var raw = File.ReadAllText(_backupFilePath);
                        existingRecords = JsonSerializer.Deserialize<List<DeletedAccountRecord>>(raw)
                                          ?? new List<DeletedAccountRecord>();
                    }
                    catch { /* file lỗi thì bắt đầu list mới */ }
                }

                // Append các bản ghi mới và tự cập nhật Note theo folder trước khi xóa
                var now = DateTime.Now;
                foreach (var acc in accounts)
                {
                    string previousFolder = string.IsNullOrWhiteSpace(acc.Folder) ? "default" : acc.Folder.Trim();
                    string currentNote = acc.Note?.Trim() ?? "";
                    if (string.IsNullOrEmpty(currentNote))
                    {
                        acc.Note = previousFolder;
                    }
                    else if (!currentNote.Equals(previousFolder, StringComparison.OrdinalIgnoreCase)
                             && !currentNote.StartsWith(previousFolder + " | ", StringComparison.OrdinalIgnoreCase))
                    {
                        acc.Note = $"{previousFolder} | {currentNote}";
                    }

                    existingRecords.Add(new DeletedAccountRecord
                    {
                        DeletedAt = now,
                        Reason = reason,
                        Account = acc
                    });
                }

                File.WriteAllText(_backupFilePath,
                    JsonSerializer.Serialize(existingRecords, new JsonSerializerOptions { WriteIndented = true }));

                Log($"System: Backed up {accounts.Count} deleted account(s) → accounts_deleted_backup.json");
            }
            catch (Exception ex) { Log($"Error backing up deleted accounts: {ex.Message}"); }
        }

        private string FormatAccountSimple(FacebookAccount acc, string format)
        {
            switch (format)
            {
                case "UID": return acc.Uid;
                case "Pass": return acc.Password;
                case "UID|Pass": return $"{acc.Uid}|{acc.Password}";
                case "Cookie": return acc.Cookie;
                case "Token": return acc.Token;
                case "UID|Pass|Cookie": return $"{acc.Uid}|{acc.Password}|{acc.Cookie}";
                case "UID|Pass|2FA": return $"{acc.Uid}|{acc.Password}|{acc.TwoFA}";
                case "User|Pass|2FA": return $"{acc.UserName}|{acc.Password}|{acc.TwoFA}";
                case "Full": return ProcessHelper.FormatAccountForPython(acc);
                case "Language": return acc.Language ?? "";
                default: return acc.Uid;
            }
        }

        private void BulkEdit(object parameter)
        {
            if (parameter is not object[] values || values.Length < 2) return;
            string field = values[0] as string;
            var selectedItems = values[1] as IList;
            if (selectedItems == null || selectedItems.Count == 0 || string.IsNullOrEmpty(field)) return;
            var firstAcc = selectedItems[0] as FacebookAccount;
            if (firstAcc == null) return;

            // Trường hợp đặc biệt: Folder → dùng dialog chọn folder có sẵn
            if (field == "Folder")
            {
                // Lọc bỏ "All Folder" để không cho chuyển vào đó
                var selectableFolders = Folders.Where(f => f != "All Folder").ToList();
                if (selectableFolders.Count == 0)
                {
                    System.Windows.MessageBox.Show("Chưa có thư mục nào. Hãy tạo thư mục trước.", "Thông báo",
                        System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Information);
                    return;
                }

                var folderVm = new Views.SelectFolderViewModel(
                    selectableFolders,
                    firstAcc.Folder ?? "default",
                    selectedItems.Count);

                var folderWin = new Views.SelectFolderWindow
                {
                    DataContext = folderVm,
                    Owner = System.Windows.Application.Current.MainWindow
                };
                folderVm.RequestClose += () =>
                {
                    try { folderWin.DialogResult = folderVm.DialogResult; } catch { }
                    folderWin.Close();
                };

                if (folderWin.ShowDialog() == true && !string.IsNullOrEmpty(folderVm.SelectedFolder))
                {
                    string newFolder = folderVm.SelectedFolder;
                    foreach (FacebookAccount acc in selectedItems)
                        acc.Folder = newFolder;
                    SaveAccounts();
                    UpdateFolderStatistics();
                    Log($"System: Moved {selectedItems.Count} accounts to folder '{newFolder}'.");
                }
                return;
            }

            // Các field khác: dùng EditValueWindow bình thường
            string initialValue = "";
            switch (field)
            {
                case "UserName": initialValue = firstAcc.UserName; break;
                case "Password": initialValue = firstAcc.Password; break;
                case "Cookie": initialValue = firstAcc.Cookie; break;
                case "Token": initialValue = firstAcc.Token; break;
                case "Proxy": initialValue = firstAcc.Proxy; break;
                case "2FA": initialValue = firstAcc.TwoFA; break;
                case "Note": initialValue = firstAcc.Note; break;
                case "Email": initialValue = firstAcc.Email; break;
                case "PassEmail": initialValue = firstAcc.PassEmail; break;
            }

            var vm = new EditValueViewModel($"Sửa {field}", $"Nhập {field} mới:", initialValue);
            var win = new EditValueWindow { DataContext = vm, Owner = System.Windows.Application.Current.MainWindow };
            vm.RequestClose += () => { try { win.DialogResult = vm.DialogResult; } catch { } win.Close(); };

            if (win.ShowDialog() == true)
            {
                string newValue = vm.Value;
                foreach (FacebookAccount acc in selectedItems)
                {
                    switch (field)
                    {
                        case "UserName": acc.UserName = newValue; break;
                        case "Password": acc.Password = newValue; break;
                        case "Cookie": acc.Cookie = newValue; break;
                        case "Token": acc.Token = newValue; break;
                        case "Proxy": acc.Proxy = newValue; break;
                        case "2FA": acc.TwoFA = newValue; break;
                        case "Note": acc.Note = newValue; break;
                        case "Email": acc.Email = newValue; break;
                        case "PassEmail": acc.PassEmail = newValue; break;
                    }
                }
                SaveAccounts();
                Log($"System: Bulk edited '{field}' for {selectedItems.Count} items.");
            }
        }

        private async void RunPythonScript(string mode, IList selectedList, string viewMode = "www")
        {
            var selected = selectedList?.Cast<FacebookAccount>().ToList() ?? new List<FacebookAccount>();
            if (selected.Count == 0)
            {
                selected = Accounts.Where(a => a.IsSelected).ToList();
                if (selected.Count == 0)
                {
                    System.Windows.MessageBox.Show("Vui lòng chọn ít nhất một tài khoản.", "Thông báo", System.Windows.MessageBoxButton.OK, System.Windows.MessageBoxImage.Information);
                    return;
                }
            }

            try
            {
                IsLoading = true;
                ProgressMessage = "Đang khởi tạo...";
                ProgressTotal = 0; // Hide progress bar for now
                string baseDir = AppDomain.CurrentDomain.BaseDirectory;
                string logicDir = Path.Combine(baseDir, "Logic");
                if (!File.Exists(Path.Combine(logicDir, "main.py")))
                {
                    logicDir = Path.GetFullPath(Path.Combine(baseDir, @"..\..\..\Logic"));
                }
                string resourcesDir = Path.Combine(logicDir, "resources");
                if (!Directory.Exists(resourcesDir)) Directory.CreateDirectory(resourcesDir);

                // --- PROXY ASSIGNMENT LOGIC ---
                var settings = Views.SettingsViewModel.Load();
                var proxyList = settings.ProxyList?.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries).ToList() ?? new List<string>();
                Random rnd = new Random();
                bool needSave = false;

                foreach (var acc in selected)
                {
                    if (string.IsNullOrEmpty(acc.Proxy))
                    {
                        if (settings.ProxyMethod == 1 && proxyList.Count > 0)
                        {
                            acc.Proxy = proxyList[rnd.Next(proxyList.Count)];
                            needSave = true;
                        }
                        else if (settings.ProxyMethod == 2 && !string.IsNullOrEmpty(settings.KiotProxyKey))
                        {
                            acc.Proxy = settings.KiotProxyKey;
                            needSave = true;
                        }
                    }
                }
                
                if (needSave)
                {
                    SaveAccounts();
                    System.Windows.Application.Current.Dispatcher.Invoke(() => ItemsView?.Refresh());
                }
                // -----------------------------

                string cookieFile = Path.Combine(resourcesDir, "account.txt");
                var accountLines = ProcessHelper.BuildAccountLines(selected);
                File.WriteAllLines(cookieFile, accountLines);

                var fullConfig = new
                {
                    SelectedAccounts = selected.Select(a => a.Uid).ToList(),
                    SelectedAccountsInfo = accountLines,
                    ProxyMethod = settings.ProxyMethod,
                    ProxyList = proxyList,
                    KiotProxyKey = settings.KiotProxyKey ?? "",
                    ProfilePath = settings.ProfilePath ?? "",
                    DisableImageLoad = settings.DisableImageLoad,
                    IsResetDcom = false,
                    ResetDcomAfter = 2,
                    MaxThreads = selected.Count > 0 ? selected.Count : 3,
                    LoginMode = "www",
                    ViewMode = "www"
                };
                string jsonConfig = System.Text.Json.JsonSerializer.Serialize(fullConfig);
                string configPath = Path.Combine(logicDir, "view_chrome_config.json");
                File.WriteAllText(configPath, jsonConfig);

                var psi = new System.Diagnostics.ProcessStartInfo
                {
                    FileName = "python",
                    Arguments = $"-u main.py {mode} view_chrome_config.json",
                    WorkingDirectory = logicDir,
                    UseShellExecute = false,
                    CreateNoWindow = true
                };

                var proc = System.Diagnostics.Process.Start(psi);
                _currentProcess = proc;
                if (proc != null)
                {
                    ProgressMessage = "Đang khởi chạy luồng...";
                    await Task.Delay(1500); // Giữ loading 1.5s để thể hiện logic C# đã xử lý xong
                }

                Log($"System: Đã khởi chạy thành công script Python (chế độ {mode}) cho {selected.Count} tài khoản.");
            }
            catch (Exception ex)
            {
                Log($"Error running script: {ex.Message}");
            }
            finally
            {
                IsLoading = false;
            }
        }

        private void RunLoginUserPass(List<FacebookAccount> selected, int threads, string runMode, bool isResetDcom = false, int resetDcomAfter = 2)
        {
            if (selected == null || selected.Count == 0) return;

            try
            {
                IsLoading = true;
                ProgressTotal = selected.Count;
                ProgressCurrent = selected.Count > 0 ? 1 : 0;
                ProgressMessage = $"Đang đăng nhập...";

                string baseDir = AppDomain.CurrentDomain.BaseDirectory;
                string logicDir = Path.Combine(baseDir, "Logic");
                if (!File.Exists(Path.Combine(logicDir, "main.py")))
                {
                    logicDir = Path.GetFullPath(Path.Combine(baseDir, @"..\..\..\Logic"));
                }
                string resourcesDir = Path.Combine(logicDir, "resources");
                if (!Directory.Exists(resourcesDir)) Directory.CreateDirectory(resourcesDir);

                // --- PROXY ASSIGNMENT LOGIC (Giống ViewInChrome / Line 398) ---
                var settings = Views.SettingsViewModel.Load();
                var proxyList = settings.ProxyList?.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries).ToList() ?? new List<string>();
                Random rnd = new Random();
                bool needSave = false;

                foreach (var acc in selected)
                {
                    if (string.IsNullOrEmpty(acc.Proxy))
                    {
                        if (settings.ProxyMethod == 1 && proxyList.Count > 0)
                        {
                            acc.Proxy = proxyList[rnd.Next(proxyList.Count)];
                            needSave = true;
                        }
                        else if (settings.ProxyMethod == 2 && !string.IsNullOrEmpty(settings.KiotProxyKey))
                        {
                            acc.Proxy = settings.KiotProxyKey;
                            needSave = true;
                        }
                    }
                }

                if (needSave)
                {
                    SaveAccounts();
                    System.Windows.Application.Current.Dispatcher.Invoke(() => ItemsView?.Refresh());
                }
                // -------------------------------------------------------------

                string cookieFile = Path.Combine(resourcesDir, "account.txt");
                var accountLines = ProcessHelper.BuildAccountLines(selected);
                File.WriteAllLines(cookieFile, accountLines);

                var fullConfig = new
                {
                    SelectedAccounts = selected.Select(a => a.Uid).ToList(),
                    SelectedAccountsInfo = accountLines,
                    ProxyMethod = settings.ProxyMethod,
                    ProxyList = proxyList,
                    KiotProxyKey = settings.KiotProxyKey ?? "",
                    ProfilePath = settings.ProfilePath ?? "",
                    DisableImageLoad = settings.DisableImageLoad,
                    IsResetDcom = isResetDcom,
                    ResetDcomAfter = resetDcomAfter,
                    MaxThreads = threads,
                    LoginMode = "www",
                    LoginMethod = 0
                };
                string jsonConfig = System.Text.Json.JsonSerializer.Serialize(fullConfig);
                string configPath = Path.Combine(logicDir, "login_user_pass_config.json");
                File.WriteAllText(configPath, jsonConfig);

                var psi = new System.Diagnostics.ProcessStartInfo
                {
                    FileName = "python",
                    Arguments = "-u main.py login_user_pass login_user_pass_config.json",
                    WorkingDirectory = logicDir,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    StandardOutputEncoding = Encoding.UTF8,
                    StandardErrorEncoding = Encoding.UTF8
                };
                psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";

                var proc = new System.Diagnostics.Process { StartInfo = psi, EnableRaisingEvents = true };
                _currentProcess = proc;

                proc.OutputDataReceived += (s, e) =>
                {
                    if (!string.IsNullOrEmpty(e.Data))
                    {
                        System.Windows.Application.Current.Dispatcher.Invoke(() =>
                        {
                            Log(e.Data);

                            var matchProgress = System.Text.RegularExpressions.Regex.Match(e.Data, @"UI_PROGRESS\|(\d+)\|(\d+)");
                            if (matchProgress.Success)
                            {
                                if (int.TryParse(matchProgress.Groups[1].Value, out int curr))
                                    ProgressCurrent = curr;
                                if (int.TryParse(matchProgress.Groups[2].Value, out int total))
                                    ProgressTotal = total;
                            }

                            var match = System.Text.RegularExpressions.Regex.Match(e.Data, @"\[(.*?)\]\s*UI_STATUS\|([a-zA-Z0-9_\s]+)");
                            if (match.Success)
                            {
                                string uidStr = match.Groups[1].Value.Trim();
                                string status = match.Groups[2].Value.Trim();
                                UpdateAccountStatus(uidStr, status);
                                ItemsView?.Refresh();
                            }

                            var matchNote = System.Text.RegularExpressions.Regex.Match(e.Data, @"\[(.*?)\]\s*UI_NOTE\|(.*)");
                            if (matchNote.Success)
                            {
                                string uidStr = matchNote.Groups[1].Value.Trim();
                                string note = matchNote.Groups[2].Value.Trim();
                                UpdateAccountNote(uidStr, note);
                                ItemsView?.Refresh();
                            }

                            var matchLang = System.Text.RegularExpressions.Regex.Match(e.Data, @"\[(.*?)\]\s*UI_LANGUAGE\|(.*)");
                            if (matchLang.Success)
                            {
                                string uidStr = matchLang.Groups[1].Value.Trim();
                                string lang = matchLang.Groups[2].Value.Trim();
                                UpdateAccountLanguage(uidStr, lang);
                            }
                        });
                    }
                };

                proc.ErrorDataReceived += (s, e) =>
                {
                    if (!string.IsNullOrWhiteSpace(e.Data))
                    {
                        System.Windows.Application.Current.Dispatcher.Invoke(() =>
                        {
                            Log($"[Python Error] {e.Data}");
                        });
                    }
                };

                proc.Exited += (s, e) =>
                {
                    if (_currentProcess == proc) _currentProcess = null;
                    System.Windows.Application.Current.Dispatcher.Invoke(() =>
                    {
                        IsLoading = false;
                        ProgressTotal = 0;
                        ProgressCurrent = 0;
                        LoadAccounts();
                        ItemsView?.Refresh();
                        Log($"System: Hoàn tất tiến trình Login User|Pass cho {selected.Count} tài khoản.");
                    });
                    proc.Dispose();
                };

                proc.Start();
                proc.BeginOutputReadLine();
                proc.BeginErrorReadLine();

                Log($"System: Đã khởi chạy tiến trình Login with User|Pass (www.facebook.com, {threads} luồng) cho {selected.Count} tài khoản.");
            }
            catch (Exception ex)
            {
                _currentProcess = null;
                IsLoading = false;
                ProgressTotal = 0;
                ProgressCurrent = 0;
                Log($"Error running Login User|Pass: {ex.Message}");
            }
        }

        private void StopCurrentProcess()
        {
            if (System.Windows.MessageBox.Show("Bạn có chắc chắn muốn hủy và dừng tiến trình đang chạy?", "Xác nhận dừng", System.Windows.MessageBoxButton.YesNo, System.Windows.MessageBoxImage.Question) == System.Windows.MessageBoxResult.Yes)
            {
                try
                {
                    if (_currentProcess != null)
                    {
                        ProcessHelper.StopProcessAndChrome(_currentProcess);
                        _currentProcess = null;
                    }
                    else
                    {
                        ProcessHelper.StopProcessAndChrome(null);
                    }
                }
                catch (Exception ex)
                {
                    Log($"Lỗi khi dừng tiến trình: {ex.Message}");
                }
                finally
                {
                    IsLoading = false;
                    ProgressTotal = 0;
                    ProgressCurrent = 0;
                    ProgressMessage = "Đã dừng tiến trình";
                    Log("System: Người dùng đã dừng tiến trình.");
                    LoadAccounts();
                    ItemsView?.Refresh();
                }
            }
        }


        private static FacebookAccount FindMatchingAccount(IEnumerable<FacebookAccount> pool, FacebookAccount target)
        {
            string targetUid = target?.Uid?.Trim();
            string targetUser = target?.UserName?.Trim();
            return pool.FirstOrDefault(a =>
                (!string.IsNullOrEmpty(targetUid) && string.Equals(a.Uid?.Trim(), targetUid, StringComparison.OrdinalIgnoreCase)) ||
                (!string.IsNullOrEmpty(targetUser) && string.Equals(a.UserName?.Trim(), targetUser, StringComparison.OrdinalIgnoreCase)));
        }

        private void MergeAccounts(List<FacebookAccount> newAccounts)
        {
            if (newAccounts == null || newAccounts.Count == 0) return;

            string targetFolder = (SelectedFolder != "All Folder" && !string.IsNullOrEmpty(SelectedFolder)) ? SelectedFolder : "default";
            var duplicates = new List<(FacebookAccount existing, FacebookAccount incoming)>();
            var accountsToAdd = new List<FacebookAccount>();

            foreach (var newAcc in newAccounts)
            {
                if (newAcc == null) continue;
                newAcc.Folder = targetFolder;

                var existing = FindMatchingAccount(Accounts, newAcc);
                if (existing != null)
                {
                    int prevIdx = duplicates.FindIndex(d => ReferenceEquals(d.existing, existing));
                    if (prevIdx >= 0)
                    {
                        UpdateAccountData(duplicates[prevIdx].incoming, newAcc);
                    }
                    else
                    {
                        duplicates.Add((existing, newAcc));
                    }
                    continue;
                }

                var pendingDup = FindMatchingAccount(accountsToAdd, newAcc);
                if (pendingDup != null)
                {
                    UpdateAccountData(pendingDup, newAcc);
                    continue;
                }

                accountsToAdd.Add(newAcc);
            }

            int updatedCount = 0;
            if (duplicates.Count > 0)
            {
                var confirmResult = System.Windows.MessageBox.Show(
                    $"Lọc trùng: {duplicates.Count} tài khoản đã tồn tại.\n\n" +
                    "• Yes: Cập nhật & ghi đè các thông tin mới từ danh sách import (ví dụ Pass, Cookie, Token, Email, 2FA, Note...) và bổ sung thông tin cũ chưa có; giữ nguyên trường cũ nếu dữ liệu mới để trống.\n" +
                    "• No: Bỏ qua tài khoản trùng, chỉ thêm tài khoản mới.",
                    "Lọc trùng",
                    System.Windows.MessageBoxButton.YesNo,
                    System.Windows.MessageBoxImage.Question);

                if (confirmResult == System.Windows.MessageBoxResult.Yes)
                {
                    _isBulkOperation = true;
                    try
                    {
                        foreach (var pair in duplicates)
                        {
                            UpdateAccountData(pair.existing, pair.incoming);
                        }
                    }
                    finally
                    {
                        _isBulkOperation = false;
                    }
                    updatedCount = duplicates.Count;
                }
            }

            if (accountsToAdd.Count == 0)
            {
                if (updatedCount > 0)
                {
                    SaveAccounts();
                    UpdateFolderStatistics();
                    UpdateAvailableStatuses();
                    OnPropertyChanged(nameof(SelectedCount));
                    ItemsView?.Refresh();
                    Log($"System: Updated/overwrote {updatedCount} existing account(s).");
                }
                else
                {
                    Log("System: Skipped duplicate accounts. No accounts added.");
                }
                return;
            }

            _isBulkOperation = true;
            IsLoading = true;
            ProgressMessage = "Đang thêm...";
            ProgressTotal = accountsToAdd.Count;
            ProgressCurrent = 0;

            System.Threading.Tasks.Task.Run(() =>
            {
                try
                {
                    int startIdx = 0;
                    System.Windows.Application.Current.Dispatcher.Invoke(() => startIdx = Accounts.Count);
                    for (int i = 0; i < accountsToAdd.Count; i++)
                    {
                        var acc = accountsToAdd[i];
                        acc.Index = startIdx + i + 1;
                        System.Windows.Application.Current.Dispatcher.Invoke(() =>
                        {
                            Accounts.Add(acc);
                            ProgressCurrent = i + 1;
                        });
                        if (accountsToAdd.Count < 100) System.Threading.Thread.Sleep(5);
                    }
                }
                finally
                {
                    System.Windows.Application.Current.Dispatcher.Invoke(() =>
                    {
                        _isBulkOperation = false;
                        IsLoading = false;
                        SaveAccounts();
                        UpdateFolderStatistics();
                        UpdateAvailableStatuses();
                        OnPropertyChanged(nameof(SelectedCount));
                        ItemsView?.Refresh();
                        Log(updatedCount > 0
                            ? $"System: Added {accountsToAdd.Count} account(s), updated {updatedCount} existing account(s)."
                            : $"System: Added {accountsToAdd.Count} accounts.");
                    });
                }
            });
        }

        private static string PreferIncomingValue(string incoming, string existing)
            => !string.IsNullOrWhiteSpace(incoming) ? incoming : existing;

        private void UpdateAccountData(FacebookAccount existing, FacebookAccount incoming)
        {
            if (existing == null || incoming == null) return;

            existing.UserName = PreferIncomingValue(incoming.UserName, existing.UserName);
            existing.Uid = PreferIncomingValue(incoming.Uid, existing.Uid);
            existing.Password = PreferIncomingValue(incoming.Password, existing.Password);
            existing.Name = PreferIncomingValue(incoming.Name, existing.Name);
            existing.Birthday = PreferIncomingValue(incoming.Birthday, existing.Birthday);
            existing.Gender = PreferIncomingValue(incoming.Gender, existing.Gender);
            if (incoming.Friends > 0) existing.Friends = incoming.Friends;
            if (incoming.Groups > 0) existing.Groups = incoming.Groups;
            existing.Cookie = PreferIncomingValue(incoming.Cookie, existing.Cookie);
            existing.Token = PreferIncomingValue(incoming.Token, existing.Token);
            existing.Email = PreferIncomingValue(incoming.Email, existing.Email);
            existing.PassEmail = PreferIncomingValue(incoming.PassEmail, existing.PassEmail);
            existing.RecoveryEmail = PreferIncomingValue(incoming.RecoveryEmail, existing.RecoveryEmail);
            existing.TwoFA = PreferIncomingValue(incoming.TwoFA, existing.TwoFA);
            existing.Proxy = PreferIncomingValue(incoming.Proxy, existing.Proxy);
            existing.UserAgent = PreferIncomingValue(incoming.UserAgent, existing.UserAgent);
            existing.Status = PreferIncomingValue(incoming.Status, existing.Status);
            existing.Language = PreferIncomingValue(incoming.Language, existing.Language);
            existing.Note = PreferIncomingValue(incoming.Note, existing.Note);
            if (string.IsNullOrWhiteSpace(existing.Folder) && !string.IsNullOrWhiteSpace(incoming.Folder))
            {
                existing.Folder = incoming.Folder.Trim();
            }
        }

        private void LoadAccounts()
        {
            try
            {
                if (File.Exists(_filePath))
                {
                    var state = JsonSerializer.Deserialize<AppDataState>(File.ReadAllText(_filePath));
                    if (state?.Accounts != null) 
                    {
                        foreach (var acc in state.Accounts) 
                        {
                            acc.IsSelected = false;
                            if (acc.Language == null) acc.Language = "";
                        }
                        Accounts = state.Accounts;
                    }

                    if (state?.Folders != null) Folders = state.Folders;
                    UpdateFolderStatistics();
                    UpdateAvailableStatuses();
                }
            }
            catch (Exception ex) { Log($"Error: {ex.Message}"); }
        }

        public class AppDataState
        {
            public ObservableCollection<FacebookAccount> Accounts { get; set; } = new ObservableCollection<FacebookAccount>();
            public ObservableCollection<string> Folders { get; set; } = new ObservableCollection<string>();
        }
    }

    public class FolderStat : ViewModelBase
    {
        private string _name; public string Name { get => _name; set => SetProperty(ref _name, value); }
        private int _count; public int Count { get => _count; set => SetProperty(ref _count, value); }
    }

    /// <summary>
    /// Bản ghi lưu tài khoản đã bị xóa kèm thời điểm và lý do xóa.
    /// Được append vào file accounts_deleted_backup.json để phục hồi khi cần.
    /// </summary>
    public class DeletedAccountRecord
    {
        public DateTime DeletedAt { get; set; }
        public string Reason { get; set; }
        public FacebookAccount Account { get; set; }
    }
}

