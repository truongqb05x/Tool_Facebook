using System.Windows;

namespace FPlusClone.Views
{
    public partial class LikePostSettingsWindow : Window
    {
        public LikePostSettingsWindow()
        {
            InitializeComponent();
        }

        private void Close_Click(object sender, RoutedEventArgs e)
        {
            if (DataContext is FPlusClone.ViewModels.TabLikePostViewModel vm)
            {
                vm.SaveUIConfig();
            }
            this.Close();
        }
    }
}
