using System.Windows;

namespace FPlusClone.Views
{
    public partial class PostSettingsWindow : Window
    {
        public PostSettingsWindow()
        {
            InitializeComponent();
        }

        private void Close_Click(object sender, RoutedEventArgs e)
        {
            this.Close();
        }
    }
}
