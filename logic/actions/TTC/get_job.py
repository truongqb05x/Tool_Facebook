import requests

ACCESS_TOKEN = "6fb5ebe26f9b04a484b5d8ad84dc2a01"
NICK_CHAY = "100091554605205"

def fetch_ttc_jobs(access_token=None, nick_chay=None):
    """
    Fetches jobs from TuongTacCheo API.
    Returns a list of job dictionaries, e.g., [{"idpost": "...", "idfb": "...", "link": "..."}, ...]
    """
    token = access_token if access_token else ACCESS_TOKEN
    uid_nick = nick_chay if nick_chay else NICK_CHAY
    session = requests.Session()

    try:
        # Login
        login = session.post(
            "https://tuongtaccheo.com/logintoken.php",
            data={"access_token": token},
            timeout=10
        )

        # Lấy job
        headers = {
            "User-Agent": "Mozilla/5.0",
            "Referer": "https://tuongtaccheo.com/kiemtien/likepostvipre/",
            "X-Requested-With": "XMLHttpRequest"
        }

        response = session.get(
            "https://tuongtaccheo.com/kiemtien/likepostvipre/getpost.php",
            params={
                "nickchay": uid_nick
            },
            headers=headers,
            timeout=10
        )

        res_data = response.json()
        if isinstance(res_data, dict):
            err_msg = res_data.get("error") or res_data.get("mess") or str(res_data)
            print(f"⚠️ [TTC] Phản hồi: {err_msg}")
            return []

        if isinstance(res_data, list):
            valid_jobs = [j for j in res_data if isinstance(j, dict) and "idpost" in j]
            print(f" Tìm thấy {len(valid_jobs)} nhiệm vụ TTC")
            return valid_jobs

        return []
    except Exception as e:
        print(f" Lỗi khi fetch job TTC: {e}")
        return []

if __name__ == "__main__":
    jobs = fetch_ttc_jobs()
