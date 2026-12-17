// 452: Trade Controller ilovasi. Oyna serverdagi Mini App'ni ochadi, shuning uchun interfeys yangilanishlari
// ilovani qayta o'rnatmasdan darhol keladi. Boshqa saytlarga (t.me, birjalar va h.k.) o'tishlar tizim
// brauzerida/Telegram'da ochiladi.
// 676: kompyuter (Windows/macOS) va Android uchun bitta kod — Android'da mobil ko'rinish (/app?desk=1&m=1).

use tauri::{WebviewUrl, WebviewWindowBuilder};
use tauri_plugin_opener::OpenerExt;
#[cfg(desktop)]
use tauri::Manager;

// 484: asosiy manzil — o'z domenimiz; eski Railway manzili ham o'z sayt sifatida qabul qilinadi (o'tish davri)
const HOST: &str = "tradecontroller.app";
const HOSTS: [&str; 2] = ["tradecontroller.app", "web-production-addc3.up.railway.app"];

#[cfg(desktop)]
const START: &str = "/app?desk=1";
#[cfg(mobile)]
const START: &str = "/app?desk=1&m=1";

// 471: sahifa ilova ichida ekanini bilsin — tashqi havolalar tizim brauzerida ochiladi.
// 693: __TC_VER — ilova versiyasi (yangilanish xabari uchun)
// 676: __TC_MOBILE — telefonda tablar qobig'i (/desk) emas, mobil ko'rinish
#[cfg(desktop)]
const INIT: &str = concat!("window.__TC_DESKTOP = 1; window.__TC_VER = \"", env!("CARGO_PKG_VERSION"), "\";");
#[cfg(mobile)]
const INIT: &str = concat!("window.__TC_DESKTOP = 1; window.__TC_MOBILE = 1; window.__TC_VER = \"", env!("CARGO_PKG_VERSION"), "\";");

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let b = tauri::Builder::default();
    #[cfg(desktop)]
    let b = b.plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
        if let Some(w) = app.get_webview_window("main") {
            let _ = w.unminimize();
            let _ = w.set_focus();
        }
    }));
    b.plugin(tauri_plugin_opener::init())
        .setup(|app| {
            let h = app.handle().clone();
            let url = format!("https://{HOST}{START}");
            let w = WebviewWindowBuilder::new(app, "main", WebviewUrl::External(url.parse().unwrap()))
                .initialization_script(INIT)
                .on_navigation(move |u| {
                    let own = u.host_str().map_or(false, |h| HOSTS.contains(&h));
                    // 698: `javascript:` — sahifa ichidagi skript (Android'da menyuda `javascript:window.scrollTo(0,0)` keldi),
                    // tashqi havola emas; avval tizim brauzeriga yuborilib Google qidiruvida ochilardi.
                    if own || matches!(u.scheme(), "about" | "data" | "blob" | "tauri" | "javascript") {
                        return true;
                    }
                    // 692: Android'da bu chaqiruv UI oqimida; opener plagini javobni shu oqimda kutadi → qulf (ANR).
                    // Shuning uchun tashqi havola alohida oqimda ochiladi.
                    let (h, s) = (h.clone(), u.to_string());
                    std::thread::spawn(move || {
                        let _ = h.opener().open_url(s, None::<&str>);
                    });
                    false
                });
            #[cfg(desktop)]
            let w = w
                .title("Trade Controller")
                .inner_size(1360.0, 860.0)
                .min_inner_size(400.0, 560.0)
                .center();
            w.build()?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("Trade Controller ishga tushmadi");
}
