using System;
using System.IO;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Windows;
using System.Windows.Input;
using System.Windows.Media;

namespace FPlusClone.Views
{
    public partial class LoginUserPassWindow : Window
    {
        public int Threads { get; private set; } = 3;
        public string RunMode { get; private set; } = "m";
        public bool IsResetDcom { get; private set; } = false;
        public int ResetDcomAfter { get; private set; } = 2;

        public LoginUserPassWindow(int accountCount = 0)
        {
            InitializeComponent();

            RadioModeM.Checked += (s, e) => UpdateModeStyle();
            RadioModeWww.Checked += (s, e) => UpdateModeStyle();
            UpdateModeStyle();

            CheckKiotProxySetting();
            LoadConfig();
        }

        private void CheckKiotProxySetting()
        {
            try
            {
                var settings = SettingsViewModel.Load();
                bool isKiot = settings != null && settings.ProxyMethod == 2;
                BorderKiotProxy.Visibility = isKiot ? Visibility.Visible : Visibility.Collapsed;
            }
            catch
            {
                BorderKiotProxy.Visibility = Visibility.Collapsed;
            }
        }

        private void ChkResetDcom_CheckedChanged(object sender, RoutedEventArgs e)
        {
            if (TxtResetDcomAfter != null)
            {
                bool isChecked = ChkResetDcom.IsChecked == true;
                TxtResetDcomAfter.IsEnabled = isChecked;
                if (BorderResetDcomBox != null)
                {
                    BorderResetDcomBox.Opacity = isChecked ? 1.0 : 0.6;
                }
            }
        }

        private void LoadConfig()
        {
            try
            {
                string configPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "login_user_pass_ui.json");
                if (File.Exists(configPath))
                {
                    string json = File.ReadAllText(configPath);
                    using var doc = JsonDocument.Parse(json);
                    var root = doc.RootElement;
                    if (root.TryGetProperty("Threads", out var tProp) && tProp.TryGetInt32(out int t) && t > 0)
                    {
                        TxtThreads.Text = t.ToString();
                    }
                    if (root.TryGetProperty("RunMode", out var mProp))
                    {
                        string mode = mProp.GetString();
                        if (mode == "www")
                        {
                            RadioModeWww.IsChecked = true;
                            RadioModeM.IsChecked = false;
                        }
                        else
                        {
                            RadioModeM.IsChecked = true;
                            RadioModeWww.IsChecked = false;
                        }
                    }
                    if (root.TryGetProperty("IsResetDcom", out var rProp))
                    {
                        ChkResetDcom.IsChecked = rProp.GetBoolean();
                    }
                    if (root.TryGetProperty("ResetDcomAfter", out var aProp) && aProp.TryGetInt32(out int a) && a > 0)
                    {
                        TxtResetDcomAfter.Text = a.ToString();
                    }
                }
            }
            catch { }
        }

        private void SaveConfig()
        {
            try
            {
                string configPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "login_user_pass_ui.json");
                var cfg = new
                {
                    Threads = Threads,
                    RunMode = RunMode,
                    IsResetDcom = IsResetDcom,
                    ResetDcomAfter = ResetDcomAfter
                };
                File.WriteAllText(configPath, JsonSerializer.Serialize(cfg));
            }
            catch { }
        }

        private void UpdateModeStyle()
        {
            bool isM = RadioModeM?.IsChecked == true;
            if (BorderModeM != null && BorderModeWww != null)
            {
                BorderModeM.BorderBrush = isM ? new SolidColorBrush((Color)ColorConverter.ConvertFromString("#1877F2")) : new SolidColorBrush((Color)ColorConverter.ConvertFromString("#E2E8F0"));
                BorderModeM.BorderThickness = isM ? new Thickness(1.5) : new Thickness(1);

                BorderModeWww.BorderBrush = !isM ? new SolidColorBrush((Color)ColorConverter.ConvertFromString("#1877F2")) : new SolidColorBrush((Color)ColorConverter.ConvertFromString("#E2E8F0"));
                BorderModeWww.BorderThickness = !isM ? new Thickness(1.5) : new Thickness(1);
            }
        }

        private void SelectModeM_Click(object sender, MouseButtonEventArgs e)
        {
            RadioModeM.IsChecked = true;
        }

        private void SelectModeWww_Click(object sender, MouseButtonEventArgs e)
        {
            RadioModeWww.IsChecked = true;
        }

        private void TxtThreads_PreviewTextInput(object sender, TextCompositionEventArgs e)
        {
            e.Handled = !Regex.IsMatch(e.Text, @"^[0-9]+$");
        }

        private void BtnContinue_Click(object sender, RoutedEventArgs e)
        {
            if (!int.TryParse(TxtThreads.Text.Trim(), out int threads) || threads < 1)
            {
                MessageBox.Show("Vui lòng nhập số luồng hợp lệ (tối thiểu là 1).", "Cảnh báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                TxtThreads.Focus();
                return;
            }

            if (BorderKiotProxy.Visibility == Visibility.Visible && ChkResetDcom.IsChecked == true)
            {
                if (!int.TryParse(TxtResetDcomAfter.Text.Trim(), out int resetAfter) || resetAfter < 1)
                {
                    MessageBox.Show("Vui lòng nhập số lần reset DCOM/Proxy hợp lệ (tối thiểu là 1).", "Cảnh báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                    TxtResetDcomAfter.Focus();
                    return;
                }
                IsResetDcom = true;
                ResetDcomAfter = resetAfter;
            }
            else
            {
                IsResetDcom = false;
                ResetDcomAfter = int.TryParse(TxtResetDcomAfter?.Text?.Trim(), out int r) && r > 0 ? r : 2;
            }

            Threads = threads;
            RunMode = RadioModeWww.IsChecked == true ? "www" : "m";

            SaveConfig();

            DialogResult = true;
            Close();
        }

        private void BtnCancel_Click(object sender, RoutedEventArgs e)
        {
            DialogResult = false;
            Close();
        }
    }
}
