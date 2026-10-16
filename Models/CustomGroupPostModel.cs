using System.ComponentModel;
using System.Runtime.CompilerServices;

namespace FPlusClone.Models
{
    public class CustomGroupPostModel : INotifyPropertyChanged
    {
        private string _groupId;
        public string GroupId { get => _groupId; set { _groupId = value; OnPropertyChanged(); } }

        private string _content;
        public string Content { get => _content; set { _content = value; OnPropertyChanged(); } }

        // "Text", "Image", "Video"
        private string _postType = "Text";
        public string PostType { get => _postType; set { _postType = value; OnPropertyChanged(); OnPropertyChanged(nameof(TypeLabel)); } }

        // Đường dẫn ảnh hoặc video
        private string _mediaPath;
        public string MediaPath { get => _mediaPath; set { _mediaPath = value; OnPropertyChanged(); } }

        public string TypeLabel
        {
            get
            {
                if (PostType == "Image") return "Ảnh";
                if (PostType == "Video") return "Video";
                return "Text";
            }
        }

        public event PropertyChangedEventHandler PropertyChanged;
        protected void OnPropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
        }
    }
}
