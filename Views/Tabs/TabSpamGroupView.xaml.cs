using System.Windows;
using System.Windows.Controls;
using FPlusClone.ViewModels;

namespace FPlusClone.Views.Tabs
{
    public partial class TabSpamGroupView : UserControl
    {
        public TabSpamGroupView() { InitializeComponent(); }

        private void BtnStop_Click(object sender, RoutedEventArgs e)
        {
            if (MessageBox.Show("Bạn có chắc chắn muốn dừng tiến trình?", "Xác nhận", MessageBoxButton.YesNo, MessageBoxImage.Question) == MessageBoxResult.Yes)
            {
                if (DataContext is TabSpamGroupViewModel vm && vm.StopTaskCommand.CanExecute(null))
                {
                    vm.StopTaskCommand.Execute(null);
                    MessageBox.Show("Đã dừng tiến trình thành công!", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Information);
                }
            }
        }

        private void ChkWwwFb_Click(object sender, RoutedEventArgs e)
        {
            if (chkWwwFb.IsChecked == true)
            {
                chkMobileFb.IsChecked = false;
            }
            else
            {
                chkWwwFb.IsChecked = true;
            }
        }

        private void ChkMobileFb_Click(object sender, RoutedEventArgs e)
        {
            if (chkMobileFb.IsChecked == true)
            {
                chkWwwFb.IsChecked = false;
            }
            else
            {
                chkWwwFb.IsChecked = true;
                chkMobileFb.IsChecked = false;
            }
        }

        private void BtnAdvancedSettings_Click(object sender, RoutedEventArgs e)
        {
            var settingsWindow = new FPlusClone.Views.SpamGroupSettingsWindow();
            settingsWindow.DataContext = this.DataContext;
            settingsWindow.ShowDialog();
        }
    }
}
