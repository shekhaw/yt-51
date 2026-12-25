-- Interactive Audio, 48fps AI RIFE, Loading Bar & Picture Controls for YouTube 5.1 (mpv 0.42+)
local mp = require("mp")
local input = require("mp.input")
local assdraw = require("mp.assdraw")

local UPMIX_FILTER = "lavfi=[pan=5.1|FL=FL|FR=FR|FC=0.5*FL+0.5*FR|LFE=0.5*FL+0.5*FR|BL=0.7*FL|BR=0.7*FR]"
local RIFE_VPY = mp.get_script_directory() and (mp.get_script_directory():gsub("\\", "/") .. "/rife_60fps.vpy") or "rife_60fps.vpy"

local btn_visible = false
local hide_timer = nil
local is_loading = false
local load_step = 0
local load_timer = nil
local ov = mp.create_osd_overlay("ass-events")
local load_ov = mp.create_osd_overlay("ass-events")

local function draw_loading()
    if not is_loading then
        load_ov:remove()
        return
    end
    local w, h = mp.get_osd_size()
    if not w or w <= 0 then return end
    local bw, bh = 300, 62
    local bx = (w - bw) / 2
    local by = (h - bh) / 2
    local bar_w = 240
    local bar_x = (w - bar_w) / 2
    local bar_y = by + 40
    local fill_w = 72
    local t = (load_step % 24) / 24
    local fill_x = bar_x + (bar_w - fill_w) * t

    local ass = assdraw.ass_new()
    ass:new_event()
    ass:pos(0, 0)
    ass:append("{\\an7\\bord1\\shad0\\1c&H181412&\\1a&H33&\\3c&HFFFFFF&\\3a&HAA&}")
    ass:draw_start()
    ass:round_rect_cw(bx, by, bx + bw, by + bh, 14)
    ass:draw_stop()

    ass:new_event()
    ass:pos(w / 2, by + 21)
    ass:append("{\\an5\\fnSegoe UI\\fs17\\b1\\1c&HFFFFFF&\\bord0\\shad0}Loading 5.1 stream...")

    ass:new_event()
    ass:pos(0, 0)
    ass:append("{\\an7\\bord0\\shad0\\1c&HFFFFFF&\\1a&HCC&}")
    ass:draw_start()
    ass:round_rect_cw(bar_x, bar_y, bar_x + bar_w, bar_y + 6, 3)
    ass:draw_stop()

    ass:new_event()
    ass:pos(0, 0)
    ass:append("{\\an7\\bord0\\shad0\\1c&H552DFF&\\1a&H00&}")
    ass:draw_start()
    ass:round_rect_cw(fill_x, bar_y, fill_x + fill_w, bar_y + 6, 3)
    ass:draw_stop()

    load_ov.res_x = w
    load_ov.res_y = h
    load_ov.data = ass.text
    load_ov:update()
end

local function start_loading()
    is_loading = true
    load_step = 0
    draw_loading()
    if load_timer then load_timer:kill() end
    load_timer = mp.add_periodic_timer(0.06, function()
        load_step = load_step + 1
        draw_loading()
    end)
end

local function stop_loading()
    is_loading = false
    if load_timer then
        load_timer:kill()
        load_timer = nil
    end
    draw_loading()
end

mp.register_event("start-file", start_loading)
mp.register_event("file-loaded", stop_loading)
mp.register_event("playback-restart", stop_loading)
mp.observe_property("paused-for-cache", "bool", function(_, val)
    if val then start_loading() else stop_loading() end
end)

local function current_mode_label()
    local af = mp.get_property("af", "")
    local ch = mp.get_property("audio-channels", "5.1")
    if af:find("pan=5%.1") then
        return "5.1 Upmix"
    elseif ch == "stereo" then
        return "Stereo"
    end
    return "5.1"
end

local function get_btn_rects(w, h)
    local bh = 30
    local by = h - 54
    local abw = 128
    local abx = w - 150
    local pbw = 94
    local pbx = abx - pbw - 10
    return abx, by, abw, bh, pbx, by, pbw, bh
end

local function draw_button()
    if not btn_visible then
        ov:remove()
        return
    end
    local w, h = mp.get_osd_size()
    if not w or w <= 0 then return end
    local abx, aby, abw, abh, pbx, pby, pbw, pbh = get_btn_rects(w, h)
    local alabel = "Audio: " .. current_mode_label()

    local ass = assdraw.ass_new()
    -- Audio pill
    ass:new_event()
    ass:pos(0, 0)
    ass:append("{\\an7\\bord1\\shad0\\1c&H181412&\\1a&H55&\\3c&HFFFFFF&\\3a&HAA&}")
    ass:draw_start()
    ass:round_rect_cw(abx, aby, abx + abw, aby + abh, 14)
    ass:draw_stop()
    ass:new_event()
    ass:pos(abx + abw / 2, aby + abh / 2)
    ass:append("{\\an5\\fnSegoe UI\\fs14\\b1\\1c&HFFFFFF&\\bord0\\shad0}" .. alabel)

    -- Picture pill
    ass:new_event()
    ass:pos(0, 0)
    ass:append("{\\an7\\bord1\\shad0\\1c&H181412&\\1a&H55&\\3c&HFFFFFF&\\3a&HAA&}")
    ass:draw_start()
    ass:round_rect_cw(pbx, pby, pbx + pbw, pby + pbh, 14)
    ass:draw_stop()
    ass:new_event()
    ass:pos(pbx + pbw / 2, pby + pbh / 2)
    ass:append("{\\an5\\fnSegoe UI\\fs14\\b1\\1c&HFFFFFF&\\bord0\\shad0}Picture")

    ov.res_x = w
    ov.res_y = h
    ov.data = ass.text
    ov:update()
end

local function show_button_temporarily()
    btn_visible = true
    draw_button()
    if hide_timer then hide_timer:kill() end
    hide_timer = mp.add_timeout(1.45, function()
        btn_visible = false
        draw_button()
    end)
end

local function clamp(val, lo, hi)
    if val < lo then return lo end
    if val > hi then return hi end
    return val
end

local function adj_prop(prop, delta, lo, hi, label)
    local cur = mp.get_property_number(prop, 0)
    local nxt = clamp(math.floor((cur + delta) * 100 + 0.5) / 100, lo, hi)
    mp.set_property_number(prop, nxt)
    mp.osd_message(label .. ": " .. tostring(nxt), 1.2)
end

local open_picture_menu
open_picture_menu = function(keep_open_idx)
    local sharp = mp.get_property_number("sharpen", 0)
    local cont = mp.get_property_number("contrast", 0)
    local sat = mp.get_property_number("saturation", 0)
    local gam = mp.get_property_number("gamma", 0)
    local bri = mp.get_property_number("brightness", 0)
    local deb = mp.get_property_bool("deband", false)

    local items = {
        { label = string.format("Sharpness: %.2f  [ +0.25 ]", sharp), reopen = true, action = function() adj_prop("sharpen", 0.25, 0, 2.0, "Sharpness") end },
        { label = string.format("Sharpness: %.2f  [ -0.25 ]", sharp), reopen = true, action = function() adj_prop("sharpen", -0.25, 0, 2.0, "Sharpness") end },
        { label = string.format("Contrast: %d  [ +5 ]", cont), reopen = true, action = function() adj_prop("contrast", 5, -100, 100, "Contrast") end },
        { label = string.format("Contrast: %d  [ -5 ]", cont), reopen = true, action = function() adj_prop("contrast", -5, -100, 100, "Contrast") end },
        { label = string.format("Saturation: %d  [ +5 ]", sat), reopen = true, action = function() adj_prop("saturation", 5, -100, 100, "Saturation") end },
        { label = string.format("Saturation: %d  [ -5 ]", sat), reopen = true, action = function() adj_prop("saturation", -5, -100, 100, "Saturation") end },
        { label = string.format("Highlights / Gamma: %d  [ +5 ]", gam), reopen = true, action = function() adj_prop("gamma", 5, -100, 100, "Highlights/Gamma") end },
        { label = string.format("Highlights / Gamma: %d  [ -5 ]", gam), reopen = true, action = function() adj_prop("gamma", -5, -100, 100, "Highlights/Gamma") end },
        { label = string.format("Brightness: %d  [ +5 ]", bri), reopen = true, action = function() adj_prop("brightness", 5, -100, 100, "Brightness") end },
        { label = string.format("Brightness: %d  [ -5 ]", bri), reopen = true, action = function() adj_prop("brightness", -5, -100, 100, "Brightness") end },
        { label = "Details / Deband: " .. (deb and "On (Toggle Off)" or "Off (Toggle On)"), reopen = true, action = function()
            mp.set_property_bool("deband", not deb)
            mp.osd_message("Details/Deband: " .. (not deb and "On" or "Off"), 1.2)
        end },
        { label = "Preset: Crisp & Vivid", reopen = false, action = function()
            mp.set_property_number("sharpen", 0.5)
            mp.set_property_number("contrast", 10)
            mp.set_property_number("saturation", 14)
            mp.set_property_number("gamma", 4)
            mp.set_property_number("brightness", 0)
            mp.set_property_bool("deband", true)
            mp.osd_message("Picture: Crisp & Vivid", 1.5)
        end },
        { label = "Preset: Cinema", reopen = false, action = function()
            mp.set_property_number("sharpen", 0.25)
            mp.set_property_number("contrast", 6)
            mp.set_property_number("saturation", 5)
            mp.set_property_number("gamma", -4)
            mp.set_property_number("brightness", 0)
            mp.set_property_bool("deband", true)
            mp.osd_message("Picture: Cinema", 1.5)
        end },
        { label = "Reset All Picture Settings", reopen = false, action = function()
            mp.set_property_number("sharpen", 0)
            mp.set_property_number("contrast", 0)
            mp.set_property_number("saturation", 0)
            mp.set_property_number("gamma", 0)
            mp.set_property_number("brightness", 0)
            mp.set_property_bool("deband", false)
            mp.osd_message("Picture: Reset", 1.5)
        end },
    }

    local labels = {}
    for _, it in ipairs(items) do
        table.insert(labels, it.label)
    end

    input.select({
        prompt = "Picture & Image Controls (Esc to close):",
        items = labels,
        default_item = keep_open_idx,
        submit = function(idx)
            if idx and items[idx] then
                items[idx].action()
                if items[idx].reopen then
                    mp.add_timeout(0.05, function() open_picture_menu(idx) end)
                end
            end
        end,
    })
end

local function open_audio_menu()
    local items = {
        { label = "5.1 Native (Direct / Surround)", action = function()
            mp.set_property("audio-channels", "5.1")
            mp.set_property("af", "")
            mp.osd_message("Audio: 5.1 Native", 1.5)
        end },
        { label = "5.1 Upmix (Stereo -> All 6 Speakers)", action = function()
            mp.set_property("audio-channels", "5.1")
            mp.set_property("af", UPMIX_FILTER)
            mp.osd_message("Audio: 5.1 Upmix", 1.5)
        end },
        { label = "Stereo (2.0)", action = function()
            mp.set_property("af", "")
            mp.set_property("audio-channels", "stereo")
            mp.osd_message("Audio: Stereo 2.0", 1.5)
        end },
        { label = "Toggle Repeat (" .. (mp.get_property("loop-playlist", "no") == "inf" and "On" or "Off") .. ")", action = function()
            local cur = mp.get_property("loop-playlist", "no")
            local nxt = (cur == "inf") and "no" or "inf"
            mp.set_property("loop-playlist", nxt)
            mp.osd_message("Repeat: " .. (nxt == "inf" and "On" or "Off"), 1.5)
        end },
        { label = "Toggle 48fps AI RIFE (" .. (mp.get_property("vf", ""):find("vapoursynth") and "On" or "Off") .. ")", action = function()
            local cur = mp.get_property("vf", ""):find("vapoursynth") ~= nil
            local nxt = not cur
            local vf = "vapoursynth=file=%" .. #RIFE_VPY .. "%" .. RIFE_VPY .. ":buffered-frames=4:concurrent-frames=4"
            mp.set_property("vf", nxt and vf or "")
            mp.osd_message("48fps AI RIFE: " .. (nxt and "On" or "Off"), 1.5)
        end },
        { label = "Picture / Image Controls...", action = function()
            mp.add_timeout(0.05, function() open_picture_menu(1) end)
        end },
    }

    local tracks = mp.get_property_native("track-list") or {}
    local cur_aid = mp.get_property_number("aid", 0)
    for _, t in ipairs(tracks) do
        if t.type == "audio" then
            local mark = (t.id == cur_aid) and "* " or "  "
            local desc = string.format(
                "%sTrack #%d: %s (%s%s)",
                mark,
                t.id,
                t.lang or "und",
                t.codec or "audio",
                t["demux-channel-count"] and (", " .. t["demux-channel-count"] .. "ch") or ""
            )
            local tid = t.id
            table.insert(items, {
                label = desc,
                action = function()
                    mp.set_property_number("aid", tid)
                    mp.osd_message("Audio Track #" .. tid, 1.5)
                end,
            })
        end
    end

    local labels = {}
    for _, it in ipairs(items) do
        table.insert(labels, it.label)
    end

    input.select({
        prompt = "Audio & Playback:",
        items = labels,
        submit = function(idx)
            if idx and items[idx] then
                items[idx].action()
                draw_button()
            end
        end,
    })
end

mp.add_key_binding("a", "yt51-audio-menu", open_audio_menu)
mp.add_key_binding("A", "yt51-audio-menu-upper", open_audio_menu)
mp.add_key_binding("v", "yt51-picture-menu", function() open_picture_menu(1) end)
mp.add_key_binding("V", "yt51-picture-menu-upper", function() open_picture_menu(1) end)

mp.observe_property("mouse-pos", "native", function(_, pos)
    if not pos then return end
    local w, h = mp.get_osd_size()
    if not w or w <= 0 then return end
    if pos.y > h * 0.65 then
        show_button_temporarily()
    end
end)

mp.add_key_binding("MBTN_LEFT", "yt51-btn-click", function()
    local pos = mp.get_property_native("mouse-pos")
    local w, h = mp.get_osd_size()
    if pos and w and h and btn_visible then
        local abx, aby, abw, abh, pbx, pby, pbw, pbh = get_btn_rects(w, h)
        if pos.x >= abx and pos.x <= abx + abw and pos.y >= aby and pos.y <= aby + abh then
            open_audio_menu()
            return
        end
        if pos.x >= pbx and pos.x <= pbx + pbw and pos.y >= pby and pos.y <= pby + pbh then
            open_picture_menu(1)
            return
        end
    end
    mp.commandv("cycle", "pause")
end)
