using System.Windows;

namespace FPlusClone.Views
{
    public partial class SpamPageSettingsWindow : Window
    {
        public SpamPageSettingsWindow()
        {
            InitializeComponent();
        }

        private void Close_Click(object sender, RoutedEventArgs e)
        {
            this.Close();
        }
    }
}
