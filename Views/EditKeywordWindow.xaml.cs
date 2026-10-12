using System.Collections.Generic;
using System.Linq;
using System.Windows;

namespace FPlusClone.Views
{
    public partial class EditKeywordWindow : Window
    {
        public bool IsEditMode { get; }
        public string SingleKeyword { get; private set; }
        public List<string> KeywordsList { get; private set; } = new List<string>();

        public EditKeywordWindow(string existingKeyword = "")
        {
            InitializeComponent();
            if (!string.IsNullOrWhiteSpace(existingKeyword))
            {
                IsEditMode = true;
                txtKeyword.Text = existingKeyword;
                txtHint.Visibility = Visibility.Collapsed;
                Title = "Chỉnh sửa từ khóa";
            }
            else
            {
                IsEditMode = false;
                Title = "Thêm từ khóa mới";
            }
        }

        private void Save_Click(object sender, RoutedEventArgs e)
        {
            string raw = txtKeyword.Text;
            if (string.IsNullOrWhiteSpace(raw))
            {
                MessageBox.Show("Vui lòng nhập từ khóa.", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            if (IsEditMode)
            {
                SingleKeyword = raw.Trim();
                KeywordsList = new List<string> { SingleKeyword };
            }
            else
            {
                KeywordsList = raw.Split(new[] { '\r', '\n' }, System.StringSplitOptions.RemoveEmptyEntries)
                    .Select(k => k.Trim())
                    .Where(k => !string.IsNullOrWhiteSpace(k))
                    .Distinct()
                    .ToList();

                if (KeywordsList.Count == 0)
                {
                    MessageBox.Show("Vui lòng nhập ít nhất 1 từ khóa.", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                    return;
                }
            }

            DialogResult = true;
            Close();
        }

        private void Cancel_Click(object sender, RoutedEventArgs e)
        {
            DialogResult = false;
            Close();
        }
    }
}
