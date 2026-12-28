"""Guard startup errors; automated smoke checks never open error dialogs."""
import sys
import tempfile
import time
import traceback
from pathlib import Path


class StartupIntegrityError(RuntimeError):
    """A released application is missing a startup dependency."""


def _check_startup_components():
    from component_integrity import ComponentIntegrity

    integrity = ComponentIntegrity.from_executable()
    if integrity is not None:
        result = integrity.check('core')
        if not result.ok:
            raise StartupIntegrityError(result.message())


if __name__ == '__main__':
    startup = None
    started_at = time.monotonic()
    try:
        if len(sys.argv) > 1 and sys.argv[1] == '--parallel-layout':
            from parallel_layout_worker import main as parallel_layout
            sys.exit(parallel_layout())
        if len(sys.argv) > 1 and sys.argv[1] == '--ai-ocr-worker':
            from ai_ocr_worker import main as ai_ocr_main
            sys.exit(ai_ocr_main())
        if len(sys.argv) > 1 and sys.argv[1] == '--ai-worker':
            from ai_worker import main as ai_main
            sys.exit(ai_main())
        if len(sys.argv) > 1 and sys.argv[1] == '--formula-worker':
            from formula_worker import main as formula_main
            sys.exit(formula_main())
        if len(sys.argv) > 1 and sys.argv[1] == '--render-worker':
            from render_worker import main as render_main
            sys.exit(render_main())
        _check_startup_components()
        if len(sys.argv) == 1 or not sys.argv[1].startswith('--'):
            from startup_ui import StartupUI
            startup = StartupUI(started_at)
            startup.stage('正在载入编辑器…')
        from app import main
        main(startup=startup)
    except SystemExit:
        raise
    except Exception as error:
        if startup is not None:
            startup.close()
        if len(sys.argv) > 1 and sys.argv[1] in {'--ai-worker', '--ai-ocr-worker'}:
            # AI failures are owned by the parent. Never persist a credential
            # transport traceback or open an invisible startup dialog.
            sys.exit(1)
        if len(sys.argv) > 1 and sys.argv[1] in {'--render-worker', '--formula-worker', '--parallel-layout'}:
            # The parent handles worker failure. Never strand an invisible
            # background process behind a startup error message box.
            if sys.stderr is not None:
                traceback.print_exc(file=sys.stderr)
            sys.exit(1)
        smoke = len(sys.argv)>2 and sys.argv[1]=='--smoke-test'
        log = Path(sys.argv[2]) if smoke else Path(tempfile.gettempdir())/'PaperDesk-startup.log'
        detail = traceback.format_exc()
        try:
            if smoke:
                log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(detail,encoding='utf-8')
        except OSError:
            log = None
        if not smoke:
            import ctypes
            message = str(error) if isinstance(error, StartupIntegrityError) else 'PaperDesk 启动失败。'
            if log is not None:
                message += '\n启动日志：' + str(log)
            ctypes.windll.user32.MessageBoxW(None, message, 'PaperDesk', 0x10)
        sys.exit(1)
