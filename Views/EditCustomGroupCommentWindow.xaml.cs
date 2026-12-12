using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;

namespace FPlusClone.Views
{
    public partial class EditCustomGroupCommentWindow : Window
    {
        public string GroupId { get; private set; }
        public List<string> GroupIds { get; private set; } = new List<string>();
        public ObservableCollection<string> AddedGroupIds { get; } = new ObservableCollection<string>();
        public string CommentContent { get; private set; }
        public string CommentType { get; private set; } = "Text"; // "Text" hoặc "Image"
        public string ImagePath { get; private set; }

        public EditCustomGroupCommentWindow(string groupId = "", string content = "", string commentType = "Text", string imagePath = "")
        {
            InitializeComponent();
            itemsAddedGroupIds.ItemsSource = AddedGroupIds;
            DataObject.AddPastingHandler(txtGroupId, TxtGroupId_Pasting);

            txtGroupId.Text = groupId;

            if (commentType == "Image")
            {
                rbImage.IsChecked = true;
                txtImagePath.Text = imagePath;
                txtImageCaption.Text = content;
                ShowImagePanel();
            }
            else
            {
                rbText.IsChecked = true;
                txtContent.Text = content;
                ShowTextPanel();
            }
        }

        private void CommentType_Changed(object sender, RoutedEventArgs e)
        {
            if (rbImage != null && rbImage.IsChecked == true)
                ShowImagePanel();
            else
                ShowTextPanel();
        }

        private void ShowTextPanel()
        {
            if (panelText != null) panelText.Visibility = Visibility.Visible;
            if (borderContent != null) borderContent.Visibility = Visibility.Visible;
            if (panelImage != null) panelImage.Visibility = Visibility.Collapsed;
        }

        private void ShowImagePanel()
        {
            if (panelText != null) panelText.Visibility = Visibility.Collapsed;
            if (borderContent != null) borderContent.Visibility = Visibility.Collapsed;
            if (panelImage != null) panelImage.Visibility = Visibility.Visible;
        }

        private void BrowseImage_Click(object sender, RoutedEventArgs e)
        {
            var dialog = new Microsoft.Win32.OpenFileDialog
            {
                Title = "Chọn ảnh đính kèm",
                Filter = "Image files|*.jpg;*.jpeg;*.png;*.gif;*.bmp;*.webp|All files|*.*"
            };
            if (dialog.ShowDialog() == true)
            {
                txtImagePath.Text = dialog.FileName;
            }
        }

        private static List<string> ParseGroupIdTokens(string rawText)
        {
            if (string.IsNullOrWhiteSpace(rawText)) return new List<string>();
            return rawText
                .Split(new[] { '\r', '\n', ',', ';', '\t', ' ' }, StringSplitOptions.RemoveEmptyEntries)
                .Select(t => t.Trim().Replace("|", ""))
                .Where(t => !string.IsNullOrEmpty(t))
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .ToList();
        }

        private int AddGroupIdsToList(IEnumerable<string> tokens)
        {
            int added = 0;
            foreach (var token in tokens)
            {
                if (!AddedGroupIds.Any(id => string.Equals(id, token, StringComparison.OrdinalIgnoreCase)))
                {
                    AddedGroupIds.Add(token);
                    added++;
                }
            }
            RefreshAddedIdsUi();
            return added;
        }

        private void RefreshAddedIdsUi()
        {
            bool hasItems = AddedGroupIds.Count > 0;
            panelAddedIds.Visibility = hasItems ? Visibility.Visible : Visibility.Collapsed;
            panelAddedSummary.Visibility = hasItems ? Visibility.Visible : Visibility.Collapsed;
            txtAddedCount.Text = $"Đã thêm: {AddedGroupIds.Count} ID";
        }

        private void TxtGroupId_Pasting(object sender, DataObjectPastingEventArgs e)
        {
            if (!e.DataObject.GetDataPresent(DataFormats.UnicodeText)) return;
            string pasted = e.DataObject.GetData(DataFormats.UnicodeText) as string;
            var tokens = ParseGroupIdTokens(pasted);
            if (tokens.Count > 1)
            {
                e.CancelCommand();
                AddGroupIdsToList(tokens);
                txtGroupId.Clear();
                txtGroupId.Focus();
            }
        }

        private void TxtGroupId_KeyDown(object sender, KeyEventArgs e)
        {
            if (e.Key == Key.Enter)
            {
                e.Handled = true;
                CommitInputGroupIds(showEmptyHint: false);
            }
        }

        private void AddGroupId_Click(object sender, RoutedEventArgs e)
        {
            CommitInputGroupIds(showEmptyHint: true);
        }

        private void CommitInputGroupIds(bool showEmptyHint)
        {
            var tokens = ParseGroupIdTokens(txtGroupId.Text);
            if (tokens.Count == 0)
            {
                if (showEmptyHint)
                {
                    MessageBox.Show(
                        "Vui lòng nhập hoặc dán 1 hay nhiều Group ID vào ô bên cạnh (cách nhau bằng xuống dòng, dấu phẩy hoặc khoảng trắng), sau đó bấm '+ Thêm ID'.",
                        "Thông báo", MessageBoxButton.OK, MessageBoxImage.Information);
                }
                txtGroupId.Focus();
                return;
            }

            AddGroupIdsToList(tokens);
            txtGroupId.Clear();
            txtGroupId.Focus();
        }

        private void RemoveGroupId_Click(object sender, RoutedEventArgs e)
        {
            if (sender is Button btn && btn.Tag is string idToRemove)
            {
                AddedGroupIds.Remove(idToRemove);
                RefreshAddedIdsUi();
            }
        }

        private void ClearAllGroupIds_Click(object sender, RoutedEventArgs e)
        {
            AddedGroupIds.Clear();
            RefreshAddedIdsUi();
            txtGroupId.Focus();
        }

        private void Save_Click(object sender, RoutedEventArgs e)
        {
            var finalIds = new List<string>(AddedGroupIds);
            foreach (var token in ParseGroupIdTokens(txtGroupId.Text))
            {
                if (!finalIds.Any(id => string.Equals(id, token, StringComparison.OrdinalIgnoreCase)))
                {
                    finalIds.Add(token);
                }
            }

            if (finalIds.Count == 0)
            {
                MessageBox.Show("Vui lòng nhập ít nhất một Group ID.", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                txtGroupId.Focus();
                return;
            }

            GroupIds = finalIds;
            GroupId = finalIds[0];

            if (rbImage.IsChecked == true)
            {
                CommentType = "Image";
                ImagePath = txtImagePath.Text.Trim();
                CommentContent = txtImageCaption.Text;

                if (string.IsNullOrWhiteSpace(ImagePath))
                {
                    MessageBox.Show("Vui lòng chọn ảnh đính kèm.", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
                    return;
                }
            }
            else
            {
                CommentType = "Text";
                ImagePath = string.Empty;
                CommentContent = txtContent.Text;

                if (string.IsNullOrWhiteSpace(CommentContent))
                {
                    MessageBox.Show("Vui lòng nhập nội dung comment.", "Thông báo", MessageBoxButton.OK, MessageBoxImage.Warning);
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
