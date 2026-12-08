using System.Windows;

namespace FPlusClone.Views
{
    public partial class NuoiTKSettingsWindow : Window
    {
        public NuoiTKSettingsWindow()
        {
            InitializeComponent();
        }

        private void Close_Click(object sender, RoutedEventArgs e)
        {
            this.Close();
        }
    }
}
