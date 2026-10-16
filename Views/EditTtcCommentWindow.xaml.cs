using System.Windows;
using Microsoft.Win32;
using FPlusClone.Models;

namespace FPlusClone.Views
{
    public partial class EditTtcCommentWindow : Window
    {
        public TtcCommentModel ResultComment { get; private set; }

        public EditTtcCommentWindow(TtcCommentModel existing = null)
        {
            InitializeComponent();

            if (existing != null)
            {
                txtContent.Text = existing.Content ?? "";
                if (existing.CommentType == "Image")
                {
                    rbImage.IsChecked = true;
                    txtImagePath.Text = existing.ImagePath ?? "";
                    panelImage.Visibility = Visibility.Visible;
                }
                else
                {
                    rbText.IsChecked = true;
                    panelImage.Visibility = Visibility.Collapsed;
                }
            }
        }

        private void CommentType_Changed(object sender, RoutedEventArgs e)
        {
            if (panelImage == null) return;
            panelImage.Visibility = (rbImage.IsChecked == true) ? Visibility.Visible : Visibility.Collapsed;
        }

        private void BrowseImage_Click(object sender, RoutedEventArgs e)
        {
            var dlg = new OpenFileDialog
            {
                Filter = "Image Files|*.jpg;*.jpeg;*.png;*.gif;*.bmp;*.webp|All Files|*.*",
                Title = "Chọn ảnh bình luận"
            };
            if (dlg.ShowDialog() == true)
            {
                txtImagePath.Text = dlg.FileName;
            }
        }

        private void Save_Click(object sender, RoutedEventArgs e)
        {
            string content = txtContent.Text.Trim();
            bool isImage = rbImage.IsChecked == true;
            string imagePath = txtImagePath.Text.Trim();

            if (!isImage && string.IsNullOrEmpty(content))
            {
                MessageBox.Show("Vui lòng nhập nội dung bình luận!", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            if (isImage && string.IsNullOrEmpty(imagePath))
            {
                MessageBox.Show("Vui lòng chọn file ảnh để đính kèm!", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            ResultComment = new TtcCommentModel
            {
                Content = content,
                CommentType = isImage ? "Image" : "Text",
                ImagePath = isImage ? imagePath : ""
            };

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
