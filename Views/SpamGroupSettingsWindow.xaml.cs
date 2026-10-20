using System.Windows;

namespace FPlusClone.Views
{
    public partial class SpamGroupSettingsWindow : Window
    {
        public SpamGroupSettingsWindow()
        {
            InitializeComponent();
        }

        private void Close_Click(object sender, RoutedEventArgs e)
        {
            if (DataContext is FPlusClone.ViewModels.TabSpamGroupViewModel vm)
            {
                vm.SaveUIConfig();
            }
            this.Close();
        }
    }
}
