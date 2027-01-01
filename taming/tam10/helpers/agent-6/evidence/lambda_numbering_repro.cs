using System;
class ConfirmWindowManager {
  int _shopState;
  Action a, b;
  void SetActive(bool v) {}
  void SetButtons(Action onO, Action onX) { a = onO; b = onX; }
  public void ShowGoHomeConfirm() {
    bool flag = _shopState != 0;
    string key = "ui.confirm.go_home";
    if (!flag) key = "ui.confirm.close_shop";
    Console.WriteLine(key);
    Action onO;
    Action onX;
    if (_shopState == 0) {
      onO = () => { Console.WriteLine("close-shop"); SetActive(false); };
      onX = () => { SetActive(false); };
    } else {
      onO = () => { Console.WriteLine("gohome"); SetActive(false); };
      onX = () => { SetActive(false); };
    }
    SetButtons(onO, onX);
  }
}
