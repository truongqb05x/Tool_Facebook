using System.Windows;

namespace FPlusClone.Views
{
    public partial class SpamKeywordSettingsWindow : Window
    {
        public SpamKeywordSettingsWindow()
        {
            InitializeComponent();
        }

        private void Close_Click(object sender, RoutedEventArgs e)
        {
            this.Close();
        }
    }
}
