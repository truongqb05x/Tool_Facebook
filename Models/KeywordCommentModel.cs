using System.ComponentModel;
using System.Runtime.CompilerServices;

namespace FPlusClone.Models
{
    public class KeywordCommentModel : INotifyPropertyChanged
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

        private string _commentType = "Text"; // "Text" hoặc "Image"
        public string CommentType 
        { 
            get => _commentType; 
            set 
            { 
                _commentType = value; 
                OnPropertyChanged(); 
                OnPropertyChanged(nameof(TypeLabel)); 
            } 
        }

        private string _imagePath;
        public string ImagePath 
        { 
            get => _imagePath; 
            set 
            { 
                _imagePath = value; 
                OnPropertyChanged(); 
            } 
        }

        public string TypeLabel => CommentType == "Image" ? "Ảnh" : "Text";

        public string PreviewText
        {
            get
            {
                if (string.IsNullOrWhiteSpace(Content)) return "(Trống)";
                string oneLine = Content.Replace("\r", " ").Replace("\n", " ");
                return oneLine.Length > 80 ? oneLine.Substring(0, 77) + "..." : oneLine;
            }
        }

        public event PropertyChangedEventHandler PropertyChanged;
        protected void OnPropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
        }
    }
}
