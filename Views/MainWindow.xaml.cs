using System.Text;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Data;
using System.Windows.Documents;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Navigation;
using System.Windows.Shapes;
using FPlusClone.ViewModels;
using FPlusClone.Models;



namespace FPlusClone.Views
{
    /// <summary>
    /// Interaction logic for MainWindow.xaml
    /// </summary>
    public partial class MainWindow : System.Windows.Window
    {
        public MainWindow()
        {
            InitializeComponent();
            SizeChanged += (s, e) => UpdateTabScrollButtons();
            Loaded += (s, e) => UpdateTabScrollButtons();
        }

        private void DataGrid_SelectionChanged(object sender, SelectionChangedEventArgs e)
        {
            if (e.AddedItems != null)
            {
                foreach (var item in e.AddedItems)
                {
                    if (item is FacebookAccount acc) acc.IsSelected = true;
                }
            }
            if (e.RemovedItems != null)
            {
                foreach (var item in e.RemovedItems)
                {
                    if (item is FacebookAccount acc) acc.IsSelected = false;
                }
            }
        }

        private void TabScrollViewer_ScrollChanged(object sender, ScrollChangedEventArgs e)
        {
            UpdateTabScrollButtons();
        }

        private void TabScrollViewer_PreviewMouseWheel(object sender, MouseWheelEventArgs e)
        {
            if (TabScrollViewer != null && TabScrollViewer.ScrollableWidth > 0)
            {
                double newOffset = TabScrollViewer.HorizontalOffset - (e.Delta * 0.5);
                TabScrollViewer.ScrollToHorizontalOffset(System.Math.Max(0, System.Math.Min(TabScrollViewer.ScrollableWidth, newOffset)));
                e.Handled = true;
            }
        }

        private void BtnScrollTabsLeft_Click(object sender, RoutedEventArgs e)
        {
            if (TabScrollViewer != null)
            {
                double target = System.Math.Max(0, TabScrollViewer.HorizontalOffset - 160);
                TabScrollViewer.ScrollToHorizontalOffset(target);
            }
        }

        private void BtnScrollTabsRight_Click(object sender, RoutedEventArgs e)
        {
            if (TabScrollViewer != null)
            {
                double target = System.Math.Min(TabScrollViewer.ScrollableWidth, TabScrollViewer.HorizontalOffset + 160);
                TabScrollViewer.ScrollToHorizontalOffset(target);
            }
        }

        private void UpdateTabScrollButtons()
        {
            if (TabScrollViewer == null || btnScrollTabsLeft == null || btnScrollTabsRight == null) return;

            if (TabScrollViewer.ScrollableWidth > 0)
            {
                btnScrollTabsLeft.Visibility = Visibility.Visible;
                btnScrollTabsRight.Visibility = Visibility.Visible;

                btnScrollTabsLeft.IsEnabled = TabScrollViewer.HorizontalOffset > 1;
                btnScrollTabsRight.IsEnabled = TabScrollViewer.HorizontalOffset < TabScrollViewer.ScrollableWidth - 1;
            }
            else
            {
                btnScrollTabsLeft.Visibility = Visibility.Collapsed;
                btnScrollTabsRight.Visibility = Visibility.Collapsed;
            }
        }


    }
}
