// ==UserScript==
// @name         Miruro Discord RPC Auto-Sync
// @namespace    http://tampermonkey.net/
// @version      2.2
// @description  Automatically sync watch status and video playback from Miruro to Discord RPC
// @author       Assistant
// @match        *://*.miruro.tv/*
// @match        *://*.miruro.to/*
// @match        *://*.miruro.online/*
// @match        *://*/*
// @grant        none
// @run-at       document-idle
// @allFrames    true
// ==/UserScript==

(function () {
    'use strict';

    if (window.self !== window.top) {
        setInterval(() => {
            const v = document.querySelector('video');
            if (v && v.duration) {
                window.top.postMessage({
                    type: 'MIRURO_RPC_VIDEO_STATE',
                    paused: v.paused,
                    current: v.currentTime,
                    duration: v.duration
                }, '*');
            }
        }, 1000);
        return;
    }

    if (!/miruro/i.test(window.location.hostname)) return;

    let videoState = { paused: true, current: 0, duration: 0, lastUpdated: 0 };
    let lastUrl = location.href;

    window.addEventListener('message', (event) => {
        if (event.data && event.data.type === 'MIRURO_RPC_VIDEO_STATE') {
            videoState = {
                paused: Boolean(event.data.paused),
                current: Number(event.data.current) || 0,
                duration: Number(event.data.duration) || 0,
                lastUpdated: Date.now()
            };
        }
    });

    function clean(text) {
        return (text || '').replace(/\s+/g, ' ').trim();
    }

    function getEpisode() {
        let match = location.href.match(/[?&]ep=(\d+(?:\.\d+)?)/i);
        if (match) return match[1];

        const bodyText = clean(document.body?.innerText || '');
        match = bodyText.match(/\bEpisode\s*[:#-]?\s*(\d+(?:\.\d+)?)/i);
        if (match) return match[1];

        match = bodyText.match(/\bEp\.?\s*[:#-]?\s*(\d+(?:\.\d+)?)/i);
        if (match) return match[1];

        match = location.href.match(/episode[-_\/]?(\d+(?:\.\d+)?)/i);
        if (match) return match[1];

        return '?';
    }

    function getTitle() {
        const candidates = [];
        document.querySelectorAll('h1, h2, h3').forEach(el => {
            const text = clean(el.innerText);
            if (text) candidates.push(text);
        });
        if (document.title) candidates.push(clean(document.title));

        for (let title of candidates) {
            title = title
                .replace(/\s*[-|]\s*(Miruro|Watch Anime).*$/i, '')
                .replace(/\s*Episode\s*\d+.*$/i, '')
                .trim();

            if (title.length >= 2 && title.length <= 150 && !/^miruro$/i.test(title) && !/^watch anime$/i.test(title)) {
                return title;
            }
        }
        return 'Unknown Anime';
    }

    function getCurrentVideoState() {
        if (Date.now() - videoState.lastUpdated < 3000) {
            return videoState;
        }

        const v = document.querySelector('video');
        if (v && v.duration) {
            return {
                paused: v.paused,
                current: v.currentTime,
                duration: v.duration
            };
        }

        return { paused: true, current: 0, duration: 0 };
    }

    function sendPresence() {
        const state = getCurrentVideoState();

        fetch('http://127.0.0.1:27891/presence', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                title: getTitle(),
                episode: getEpisode(),
                paused: state.paused,
                current: state.current,
                duration: state.duration,
                url: location.href
            })
        }).catch(() => {});
    }

    setInterval(() => {
        if (location.href !== lastUrl) {
            lastUrl = location.href;
            setTimeout(sendPresence, 1500);
        }
        sendPresence();
    }, 1000);

    sendPresence();
})();
