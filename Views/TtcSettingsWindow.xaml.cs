using System.Windows;

namespace FPlusClone.Views
{
    public partial class TtcSettingsWindow : Window
    {
        public TtcSettingsWindow()
        {
            InitializeComponent();
        }

        private void BtnClose_Click(object sender, RoutedEventArgs e)
        {
            this.Close();
        }
    }
}
