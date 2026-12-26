# Waybar AI Panel

Codex ve Claude kullanımını Waybar’da gösteren küçük bir Python modülü.
Çubukta kullanılan yüzde, üzerine gelince 5 saatlik ve haftalık kullanım ile
sıfırlanmaya kalan süre görünür. İki dönem açıkken çubuk ilk geçerli dönemi,
renk ise en yüksek kullanımı gösterir. Sarı eşik %75, kırmızı eşik %90.
`~` verinin 15 dakikadan eski olduğunu, `—` geçerli veri bulunmadığını belirtir.

## Kurulum

Linux, Python 3.11+, Bash ve Waybar gerekir. Menü için Rofi, kullanım sayfası
için xdg-open kurulu olmalı. Python paketi veya Claude hook’u gerekmez.

```sh
git clone https://github.com/KaanCanINC/waybar-ai-panel.git
cd waybar-ai-panel
./install.sh
~/.local/bin/ai-panel status
```

Kurulum komutu, modülü ve CSS dosyasını depoya sembolik bağlarla bağlar.
Önceki dosyaları `~/.local/state/waybar-ai-panel/` altında yedekler.
Depoyu yerinde tutun. Güncellemek için `git pull --ff-only` yeterli.

1. Waybar modülleri otomatik yüklemiyorsa config içindeki `include` listesine
   `"$HOME/.config/waybar/modules/ai-panel.jsonc"` ekleyin.
2. Örneğin `modules-right` listesine `"custom/ai-panel"` ekleyin.
3. Waybar stil dosyasının başına `@import "ai-panel.css";` ekleyin.
   Uygulama simgeleri isteğe bağlıdır. CSS, /usr/share/pixmaps altındaki
   chatgpt.png, claude-desktop.png ve antigravity.png dosyalarını kullanır.
4. Değişen yapılandırmayı Waybar’a yeniden yükleyin.

## Kullanım

Sol tık uygulama ve kota menüsünü, sağ tık kullanım sayfasını açar.
Uygulama ve kota kaynağı ayrı seçilir. İkisini bağlamak için **Kota → Seçili
uygulamayı izle** seçin. Antigravity için yalnızca uygulama seçimi var.

```sh
ai-panel quota codex both        # varsayılan
ai-panel quota claude secondary  # yalnızca haftalık
ai-panel quota follow primary    # seçili uygulamanın 5 saatlik kotası
ai-panel codex                   # uygulamayı seç
python3 -m unittest              # çevrimdışı testler
```

Komutlar için ~/.local/bin PATH içinde olmalı. Tercih ~/.config/waybar/ai-quota
dosyasında, uygulama seçimi XDG önbelleğindeki ai-panel-choice dosyasında tutulur.
Uyumlu Hyprland açılır pencere yapılandırması bu seçimi okuyabilir. Panel tuş
ataması yapmaz. claude-crab.py kuruluysa maskot menüsü ve Codex durum aktarımı açılır.

## Veri kaynakları

Codex için CODEX_HOME (varsayılan ~/.codex) altındaki son sekiz oturumun
son 2 MiB bölümlerinde rate_limits aranır. Yeni kayıt yoksa veri eski kalabilir.
Claude seçildiğinde ~/.claude/.credentials.json içindeki OAuth erişim belirteciyle
Anthropic’in belgelenmemiş api.anthropic.com/api/oauth/usage adresine en sık
180 saniyede bir istek yapılır. Bu arayüz değişebilir. Süre dolduğunda kuruluysa
`claude auth status` denenir. Gerekirse Claude Code oturumunuzu yenileyin.
Panel kota önbelleğine yalnızca zaman ve yüzdeleri yazar. Çoklu monitörler
aynı beş saniyelik önbelleği paylaşır.
