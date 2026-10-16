using System.ComponentModel;
using System.IO;
using System.Runtime.CompilerServices;

namespace FPlusClone.Models
{
    public class TtcCommentModel : INotifyPropertyChanged
    {
        private string _content;
        public string Content
        {
            get => _content;
            set
            {
                _content = value;
                OnPropertyChanged();
                OnPropertyChanged(nameof(PreviewText));
            }
        }

        // "Text" hoặc "Image"
        private string _commentType = "Text";
        public string CommentType
        {
            get => _commentType;
            set
            {
                _commentType = value;
                OnPropertyChanged();
                OnPropertyChanged(nameof(TypeLabel));
                OnPropertyChanged(nameof(PreviewText));
            }
        }

        // Đường dẫn ảnh
        private string _imagePath;
        public string ImagePath
        {
            get => _imagePath;
            set
            {
                _imagePath = value;
                OnPropertyChanged();
                OnPropertyChanged(nameof(PreviewText));
            }
        }

        public string TypeLabel => CommentType == "Image" ? "Ảnh" : "Text";

        public string PreviewText
        {
            get
            {
                if (CommentType == "Image")
                {
                    string fileName = string.IsNullOrEmpty(ImagePath) ? "Chưa chọn ảnh" : Path.GetFileName(ImagePath);
                    return string.IsNullOrEmpty(Content) ? $"[Ảnh: {fileName}]" : $"[Ảnh: {fileName}] {Content}";
                }
                return Content ?? "";
            }
        }

        public event PropertyChangedEventHandler PropertyChanged;
        protected void OnPropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
        }
    }
}
