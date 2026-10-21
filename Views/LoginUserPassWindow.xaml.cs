using System;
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

        public LoginUserPassWindow(int accountCount = 0)
        {
            InitializeComponent();

            RadioModeM.Checked += (s, e) => UpdateModeStyle();
            RadioModeWww.Checked += (s, e) => UpdateModeStyle();
            UpdateModeStyle();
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

            Threads = threads;
            RunMode = RadioModeWww.IsChecked == true ? "www" : "m";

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
