using System.ComponentModel;
using System.Runtime.CompilerServices;

namespace FPlusClone.Models
{
    public class KeywordItemModel : INotifyPropertyChanged
    {
        private string _keyword;
        public string Keyword 
        { 
            get => _keyword; 
            set 
            { 
                _keyword = value; 
                OnPropertyChanged(); 
            } 
        }

        public event PropertyChangedEventHandler PropertyChanged;
        protected void OnPropertyChanged([CallerMemberName] string propertyName = null)
        {
            PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
        }
    }
}
