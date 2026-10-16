using System.Windows;
using Microsoft.Win32;

namespace FPlusClone.Views
{
    public partial class EditCustomGroupPostWindow : Window
    {
        public string GroupId { get; private set; }
        public string PostContent { get; private set; }
        public string PostType { get; private set; } = "Text"; // "Text", "Image", "Video"
        public string MediaPath { get; private set; }

        public EditCustomGroupPostWindow(string groupId = "", string content = "", string postType = "Text", string mediaPath = "")
        {
            InitializeComponent();

            txtGroupId.Text = groupId;
            txtContent.Text = content;
            txtMediaPath.Text = mediaPath;

            if (groupId == "Nhóm đã tham gia")
            {
                chkAllJoinedGroups.IsChecked = true;
            }

            if (postType == "Image")
            {
                rbImage.IsChecked = true;
                lblMedia.Text = "Đường dẫn file ảnh:";
                panelMedia.Visibility = Visibility.Visible;
            }
            else if (postType == "Video")
            {
                rbVideo.IsChecked = true;
                lblMedia.Text = "Đường dẫn file video:";
                panelMedia.Visibility = Visibility.Visible;
            }
            else
            {
                rbText.IsChecked = true;
                panelMedia.Visibility = Visibility.Collapsed;
            }
        }

        private void ChkAllJoinedGroups_Changed(object sender, RoutedEventArgs e)
        {
            if (chkAllJoinedGroups.IsChecked == true)
            {
                txtGroupId.Text = "Nhóm đã tham gia";
                txtGroupId.IsEnabled = false;
            }
            else
            {
                if (txtGroupId.Text == "Nhóm đã tham gia")
                    txtGroupId.Text = "";
                txtGroupId.IsEnabled = true;
            }
        }

        private void PostType_Changed(object sender, RoutedEventArgs e)
        {
            if (panelMedia == null) return;

            if (rbImage != null && rbImage.IsChecked == true)
            {
                lblMedia.Text = "Đường dẫn file ảnh:";
                panelMedia.Visibility = Visibility.Visible;
            }
            else if (rbVideo != null && rbVideo.IsChecked == true)
            {
                lblMedia.Text = "Đường dẫn file video:";
                panelMedia.Visibility = Visibility.Visible;
            }
            else
            {
                panelMedia.Visibility = Visibility.Collapsed;
            }
        }

        private void BrowseMedia_Click(object sender, RoutedEventArgs e)
        {
            var dialog = new OpenFileDialog();
            if (rbVideo != null && rbVideo.IsChecked == true)
            {
                dialog.Title = "Chọn file video";
                dialog.Filter = "Video files|*.mp4;*.mov;*.avi;*.mkv|All files|*.*";
            }
            else
            {
                dialog.Title = "Chọn file ảnh";
                dialog.Filter = "Image files|*.jpg;*.jpeg;*.png;*.gif;*.bmp;*.webp|All files|*.*";
            }

            if (dialog.ShowDialog() == true)
            {
                txtMediaPath.Text = dialog.FileName;
            }
        }

        private void Save_Click(object sender, RoutedEventArgs e)
        {
            GroupId = txtGroupId.Text.Trim();
            if (string.IsNullOrWhiteSpace(GroupId))
            {
                MessageBox.Show("Vui lòng nhập Group ID hoặc chọn 'Nhóm đã tham gia'.", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            PostContent = txtContent.Text;

            if (rbImage.IsChecked == true)
            {
                PostType = "Image";
                MediaPath = txtMediaPath.Text.Trim();
                if (string.IsNullOrWhiteSpace(MediaPath))
                {
                    MessageBox.Show("Vui lòng chọn file ảnh đính kèm.", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                    return;
                }
            }
            else if (rbVideo.IsChecked == true)
            {
                PostType = "Video";
                MediaPath = txtMediaPath.Text.Trim();
                if (string.IsNullOrWhiteSpace(MediaPath))
                {
                    MessageBox.Show("Vui lòng chọn file video đính kèm.", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                    return;
                }
            }
            else
            {
                PostType = "Text";
                MediaPath = string.Empty;
                if (string.IsNullOrWhiteSpace(PostContent))
                {
                    MessageBox.Show("Vui lòng nhập nội dung bài viết.", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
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
