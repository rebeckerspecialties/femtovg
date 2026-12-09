import UIKit
import Foundation

func thermal() -> String {
    switch ProcessInfo.processInfo.thermalState {
    case .nominal: return "nominal"
    case .fair: return "fair"
    case .serious: return "serious"
    case .critical: return "critical"
    @unknown default: return "unknown"
    }
}

/// Runs fvg_run (FVG_* environment, passed with DEVICECTL_CHILD_) on a worker thread at launch and writes its
/// outputs to Library/Caches (tvOS) or Documents (iOS). FVG_QOS=bg runs it at background QoS. FVG_EXIT=1 exits
/// when done. meta-TAG.txt records the thermal state before and after.
@main
class AppDelegate: UIResponder, UIApplicationDelegate {
    let label = UILabel()

    func application(_ application: UIApplication, didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        label.numberOfLines = 0
        label.textColor = .white
        label.font = UIFont.monospacedSystemFont(ofSize: 18, weight: .regular)
        label.text = "fvg: starting"
        UIApplication.shared.isIdleTimerDisabled = true
        let env = ProcessInfo.processInfo.environment
        let thread = Thread { self.run() }
        thread.name = "fvg"
        thread.qualityOfService = env["FVG_QOS"] == "bg" ? .background : .userInitiated
        thread.stackSize = 16 << 20
        thread.start()
        return true
    }

    func application(_ application: UIApplication, configurationForConnecting connectingSceneSession: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let configuration = UISceneConfiguration(name: nil, sessionRole: connectingSceneSession.role)
        configuration.delegateClass = SceneDelegate.self
        return configuration
    }

    func run() {
        let env = ProcessInfo.processInfo.environment
        let tag = env["FVG_TAG"] ?? "run"
        if let d = Double(env["FVG_DELAY_S"] ?? ""), d > 0 { Thread.sleep(forTimeInterval: d) }
        #if os(tvOS)
        let out = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
        #else
        let out = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        #endif
        DispatchQueue.main.async { self.label.text = "fvg \(tag): \(env["FVG_MODE"] ?? "probe")" }
        var meta = "tag=\(tag) mode=\(env["FVG_MODE"] ?? "probe") thermal_start=\(thermal()) lowpower=\(ProcessInfo.processInfo.isLowPowerModeEnabled)\n"
        let t0 = Date()
        let rc = fvg_run(Bundle.main.resourcePath!, out.path)
        meta += "rc=\(rc) seconds=\(String(format: "%.1f", Date().timeIntervalSince(t0))) thermal_end=\(thermal())\n"
        try? meta.write(to: out.appendingPathComponent("meta-\(tag).txt"), atomically: true, encoding: .utf8)
        DispatchQueue.main.async { self.label.text = "fvg \(tag) done rc=\(rc)" }
        if env["FVG_EXIT"] == "1" {
            Thread.sleep(forTimeInterval: Double(env["FVG_EXIT_DELAY_S"] ?? "2") ?? 2)
            exit(0)
        }
    }
}

class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene, let app = UIApplication.shared.delegate as? AppDelegate else { return }
        let window = UIWindow(windowScene: scene)
        let vc = UIViewController()
        vc.view.backgroundColor = .black
        app.label.frame = vc.view.bounds.insetBy(dx: 60, dy: 60)
        vc.view.addSubview(app.label)
        window.rootViewController = vc
        window.makeKeyAndVisible()
        self.window = window
    }
}
