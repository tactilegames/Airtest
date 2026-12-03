import android.os.SystemClock;
import android.view.InputDevice;
import android.view.InputEvent;
import android.view.MotionEvent;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

public class FingerRelease {
    private static final int WAIT_FOR_RESULT = 1;

    private static Object manager;
    private static Method inject;
    private static Method setDisplayId;
    private static int display;

    public static void main(String[] args) throws Exception {
        display = Integer.parseInt(args[0]);
        List<float[]> fingers = new ArrayList<>();
        for (int i = 1; i < args.length; i++) {
            String[] parts = args[i].split(":");
            float x = parts.length == 3 ? Float.parseFloat(parts[1]) : 0f;
            float y = parts.length == 3 ? Float.parseFloat(parts[2]) : 0f;
            fingers.add(new float[]{Integer.parseInt(parts[0]), x, y});
        }
        connect();
        long down = SystemClock.uptimeMillis();
        boolean lifted = true;
        while (lifted && !fingers.isEmpty()) {
            int count = fingers.size();
            int action = count == 1 ? MotionEvent.ACTION_UP
                    : MotionEvent.ACTION_POINTER_UP | ((count - 1) << MotionEvent.ACTION_POINTER_INDEX_SHIFT);
            lifted = send(event(down, action, fingers, 0));
            if (lifted) {
                fingers.remove(count - 1);
            }
        }
        if (!fingers.isEmpty()) {
            lifted = send(event(down, MotionEvent.ACTION_CANCEL, fingers, MotionEvent.FLAG_CANCELED));
        }
        System.exit(lifted ? 0 : 1);
    }

    private static void connect() throws Exception {
        Class<?> cls;
        try {
            cls = Class.forName("android.hardware.input.InputManagerGlobal");
        } catch (ClassNotFoundException e) {
            cls = Class.forName("android.hardware.input.InputManager");
        }
        manager = cls.getMethod("getInstance").invoke(null);
        inject = cls.getMethod("injectInputEvent", InputEvent.class, int.class);
        try {
            setDisplayId = MotionEvent.class.getMethod("setDisplayId", int.class);
        } catch (NoSuchMethodException e) {
            setDisplayId = null;
        }
    }

    private static MotionEvent event(long down, int action, List<float[]> fingers, int flags) throws Exception {
        int count = fingers.size();
        MotionEvent.PointerProperties[] props = new MotionEvent.PointerProperties[count];
        MotionEvent.PointerCoords[] coords = new MotionEvent.PointerCoords[count];
        for (int i = 0; i < count; i++) {
            float[] finger = fingers.get(i);
            props[i] = new MotionEvent.PointerProperties();
            props[i].id = (int) finger[0];
            props[i].toolType = MotionEvent.TOOL_TYPE_FINGER;
            coords[i] = new MotionEvent.PointerCoords();
            coords[i].x = finger[1];
            coords[i].y = finger[2];
            coords[i].pressure = 1f;
            coords[i].size = 1f;
        }
        MotionEvent event = MotionEvent.obtain(down, SystemClock.uptimeMillis(), action, count, props, coords,
                0, 0, 1f, 1f, 0, 0, InputDevice.SOURCE_TOUCHSCREEN, flags);
        if (setDisplayId != null && display != 0) {
            setDisplayId.invoke(event, display);
        }
        return event;
    }

    private static boolean send(MotionEvent event) throws Exception {
        boolean ok = (Boolean) inject.invoke(manager, event, WAIT_FOR_RESULT);
        System.out.println(MotionEvent.actionToString(event.getAction()) + " fingers=" + event.getPointerCount()
                + " -> " + (ok ? "accepted" : "refused"));
        return ok;
    }
}
