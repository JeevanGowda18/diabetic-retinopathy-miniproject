import React, { useCallback, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { Mic, MicOff, Speaker, Send, ArrowLeft, RefreshCw } from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";
import { voiceApi, apiErrorMessage } from "@/api/client";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Card, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { useToast } from "@/components/ui/Toast";
import { PageHeader } from "@/components/ui/PageHeader";
import { useBackendStatus } from "@/hooks/useBackendStatus";

const LANG_ICONS: Record<string, string> = {
  en: "🇬🇧", hi: "🇮🇳", bn: "🇮🇳", te: "🇮🇳", mr: "🇮🇳", ta: "🇮🇳",
  gu: "🇮🇳", kn: "🇮🇳", ml: "🇮🇳", or: "🇮🇳", pa: "🇮🇳", as: "🇮🇳",
  ur: "🇵🇰", sa: "🇮🇳", kok: "🇮🇳", mni: "🇮🇳", sd: "🇵🇰", doi: "🇮🇳",
  ks: "🇮🇳", ne: "🇳🇵", sat: "🇮🇳", ma: "🇮🇳", br: "🇮🇳",
};

export default function VoiceAssistantPage() {
  const { t, language, setLanguage, allLanguages } = useI18n();
  const navigate = useNavigate();
  const toast = useToast();
  const { isHealthy: backendHealthy } = useBackendStatus({
    enabled: true,
    initialCheck: true,
  });

  const [mode, setMode] = useState<"voice" | "text">("voice");
  const [isListening, setIsListening] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [recognizedText, setRecognizedText] = useState("");
  const [intentResult, setIntentResult] = useState<{ intent: string; confidence: number } | null>(null);
  const [aiResponse, setAiResponse] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [inputText, setInputText] = useState("");

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  const navigateBack = () => navigate("/dashboard");

  const startRecording = async () => {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setError("Microphone not supported in this browser.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      audioChunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(audioChunksRef.current, { type: "audio/wav" });
        await processAudioBlob(blob);
      };
      recorder.start();
      mediaRecorderRef.current = recorder;
      setIsListening(true);
      setError(null);
      setTimeout(() => recorder.stop(), 10000);
    } catch (err: any) {
      setError("Microphone access denied or unavailable.");
      console.error(err);
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setIsListening(false);
    }
  };

  const processAudioBlob = async (blob: Blob) => {
    setIsProcessing(true);
    setIsListening(false);
    try {
      const formData = new FormData();
      formData.append("file", blob, "recording.wav");

      const token = localStorage.getItem("drv_access_token");
      const uploadResp = await fetch(`${import.meta.env.VITE_API_BASE || "/api"}/screenings/upload`, {
        method: "POST",
        body: formData,
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });

      if (!uploadResp.ok) throw new Error("Audio upload failed");

      setRecognizedText("Audio recorded. Uploaded for processing.");
      setIntentResult({ intent: "unknown", confidence: 0 });
      setAiResponse("Voice recording captured. Full offline ASR requires faster-whisper installation on the backend.");
    } catch (err: any) {
      setError(apiErrorMessage(err, "Voice processing failed"));
    } finally {
      setIsProcessing(false);
    }
  };

  const processText = async () => {
    if (!inputText.trim()) return;
    setIsProcessing(true);
    setError(null);
    try {
      const resp = await voiceApi.intent({ text: inputText, languageCode: language });
      const data = resp.data?.data ?? resp.data;
      setRecognizedText(inputText);
      setIntentResult(data?.intent ?? { intent: "unknown", confidence: 0 });
      setAiResponse(data?.response ?? "I'm here to help. How can I assist you?");
      setInputText("");
    } catch (err: any) {
      setError(apiErrorMessage(err, "Intent recognition failed"));
    } finally {
      setIsProcessing(false);
    }
  };

  const playTTS = async () => {
    if (!aiResponse) return;
    setIsSpeaking(true);
    try {
      await voiceApi.tts({ text: aiResponse, languageCode: language });
    } catch (err: any) {
      setError(apiErrorMessage(err, "Text-to-speech failed"));
    } finally {
      setIsSpeaking(false);
    }
  };

  const switchLanguage = (code: string) => {
    setLanguage(code as any);
    toast.success("Language switched");
  };

  return (
    <div className="relative flex min-h-screen bg-[#0b1020]">
      <PageHeader
        title="Voice Assistant"
        subtitle="Offline multilingual voice assistant for DR screening"
        icon={<Mic size={22} />}
        actions={
          <>
            <Button variant="secondary" size="sm" icon={<ArrowLeft size={15} />} onClick={navigateBack}>
              Back
            </Button>
          </>
        }
      />

      {backendHealthy === false && (
        <div className="p-4 mx-4 rounded-xl border border-rose-500/30 bg-rose-500/10">
          <div className="flex items-start gap-2">
            <MicOff size={16} className="text-rose-400 shrink-0 mt-0.5" />
            <span className="text-sm text-rose-200">
              Backend not available. Voice features require the backend server.
            </span>
          </div>
        </div>
      )}

      <div className="flex flex-1 items-center justify-center px-4 pb-10">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full max-w-2xl"
        >
          <div className="drv-panel rounded-2xl p-7 sm:p-8">

            <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Speaker size={18} className="text-[#38d5f5]" />
                <span className="text-sm font-semibold text-slate-300">Language</span>
              </div>
              <div className="flex gap-1">
                {allLanguages.slice(0, 6).map((lang) => (
                  <Button
                    key={lang.code}
                    size="sm"
                    variant={language === lang.code ? "secondary" : "outline"}
                    onClick={() => switchLanguage(lang.code)}
                    className="text-xs px-3 py-1.5"
                  >
                    {LANG_ICONS[lang.code] || "🌐"} {lang.nativeName}
                  </Button>
                ))}
                <Button size="sm" variant="outline" onClick={() => navigate("/languages")}>
                  More languages
                </Button>
              </div>
            </div>

            <div className="flex gap-4 mb-6">
              <Badge
                variant={isListening ? "success" : isSpeaking ? "info" : "neutral"}
                className="flex items-center gap-2 text-xs"
              >
                {isListening ? <Mic size={14} className="mr-1" /> : <Speaker size={14} className="mr-1" />}
                {isListening ? "Listening" : isSpeaking ? "Speaking" : "Ready"}
              </Badge>
              <Badge
                variant={backendHealthy === false ? "danger" : "neutral"}
                className="flex items-center gap-2 text-xs"
              >
                {backendHealthy === false ? "Offline" : "Online"}
              </Badge>
            </div>

            <div className="space-y-5">
              {recognizedText && (
                <Card className="p-4 border-blue-500/20 bg-blue-500/5">
                  <CardHeader
                    title="Recognized"
                    icon={<Mic size={16} className="text-blue-400" />}
                  />
                  <p className="text-sm text-slate-300">{recognizedText}</p>
                </Card>
              )}

              {intentResult && (
                <Card className="p-4 border-purple-500/20 bg-purple-500/5">
                  <CardHeader
                    title="Intent"
                    icon={<RefreshCw size={16} className="text-purple-400" />}
                  />
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-slate-300 capitalize">{intentResult.intent}</span>
                    <Badge variant="neutral">
                      {Math.round((intentResult.confidence || 0) * 100)}%
                    </Badge>
                  </div>
                </Card>
              )}

              {aiResponse && (
                <Card className="p-4 border-emerald-500/20 bg-emerald-500/5">
                  <CardHeader
                    title="Response"
                    icon={<Speaker size={16} className="text-emerald-400" />}
                  />
                  <p className="text-sm text-slate-200">{aiResponse}</p>
                  <div className="mt-3 flex gap-2">
                    <Button
                      size="sm"
                      onClick={playTTS}
                      disabled={isSpeaking}
                      variant="outline"
                    >
                      {isSpeaking ? <Speaker size={14} className="animate-pulse" /> : <Speaker size={14} />}
                      Repeat
                    </Button>
                    <p className="text-[10px] text-emerald-400/70">
                      This is not a medical diagnosis
                    </p>
                  </div>
                </Card>
              )}

              <div className="grid sm:grid-cols-2 gap-4">
                {mode === "voice" ? (
                  <Button
                    onClick={isListening ? stopRecording : startRecording}
                    disabled={!backendHealthy || isProcessing}
                    fullWidth
                    size="lg"
                    variant={isListening ? "danger" : "secondary"}
                    className="flex items-center justify-center gap-3 transition-all"
                  >
                    {isListening ? (
                      <>
                        <MicOff size={20} className="animate-pulse" />
                        <span>Stop Listening</span>
                      </>
                    ) : (
                      <>
                        <Mic size={20} />
                        <span>Speak Now</span>
                      </>
                    )}
                  </Button>
                ) : (
                  <div className="space-y-3">
                    <Input
                      label="Type your message"
                      placeholder="e.g., I want to register a patient"
                      value={inputText}
                      onChange={(e) => setInputText(e.target.value)}
                      onKeyDown={(e) => e.key === "Enter" && processText()}
                    />
                    <Button
                      onClick={processText}
                      disabled={!inputText.trim() || !backendHealthy || isProcessing}
                      fullWidth
                    >
                      {isProcessing ? <RefreshCw size={14} className="mr-2" /> : <Send size={14} />}
                      {isProcessing ? "Processing..." : "Send"}
                    </Button>
                  </div>
                )}
              </div>

              <div className="mt-4 flex items-center justify-between pt-4 border-t border-white/10">
                <span className="text-xs text-slate-400 uppercase tracking-wider">
                  Input Mode
                </span>
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    variant={mode === "voice" ? "secondary" : "outline"}
                    onClick={() => setMode("voice")}
                  >
                    <Mic size={14} className="mr-1" /> Voice
                  </Button>
                  <Button
                    size="sm"
                    variant={mode === "text" ? "secondary" : "outline"}
                    onClick={() => setMode("text")}
                  >
                    <Send size={14} className="mr-1" /> Text
                  </Button>
                </div>
              </div>
            </div>

            {error && (
              <div className="mt-4 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3" role="alert">
                <MicOff size={16} className="text-rose-400 shrink-0 mt-0.5 mr-2" />
                <span className="text-sm text-rose-200">{error}</span>
              </div>
            )}

            <p className="mt-6 text-center text-[11px] text-slate-500">
              This voice assistant is not a medical diagnosis.<br />
              Please consult a qualified doctor for medical decisions.
            </p>
          </div>
        </motion.div>
      </div>
    </div>
  );
}
