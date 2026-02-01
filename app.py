#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多言語翻訳Webアプリケーション
日本語⇔英語、日本語⇔韓国語の翻訳と画像OCR機能を提供
"""

import os
import io
import logging
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from deep_translator import GoogleTranslator
import easyocr
from PIL import Image, ImageEnhance
import numpy as np
import base64
import re

# ロギング設定
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# EasyOCRリーダーの初期化
# 注意: EasyOCRの制限により、日本語は英語との組み合わせのみサポート
# 各言語用のリーダーを個別に初期化
reader_japanese = easyocr.Reader(['ja', 'en'], gpu=False)  # 日本語と英語
reader_korean = easyocr.Reader(['ko', 'en'], gpu=False)     # 韓国語と英語
reader_english = easyocr.Reader(['en'], gpu=False)          # 英語のみ

# 言語コードマッピング（アプリケーション内部用）
LANGUAGE_MAP = {
    'ja': '日本語',
    'en': '英語',
    'ko': '韓国語'
}

def detect_language(text):
    """テキストの言語を自動検出"""
    try:
        # deep-translatorには言語検出機能がないため、簡易的な検出を行う
        # 日本語の文字が含まれているかチェック
        if re.search(r'[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FAF]', text):
            return 'ja'
        # 韓国語の文字が含まれているかチェック
        elif re.search(r'[\uAC00-\uD7AF]', text):
            return 'ko'
        # デフォルトは英語
        else:
            return 'en'
    except Exception as e:
        logger.error(f"言語検出エラー: {e}")
        return 'ja'  # デフォルトは日本語

@app.route('/')
def index():
    """メインページ"""
    return render_template('index.html')

@app.route('/api/translate', methods=['POST'])
def translate():
    """翻訳APIエンドポイント"""
    try:
        data = request.get_json()
        text = data.get('text', '').strip()
        source_lang = data.get('source_lang', 'auto')
        target_lang = data.get('target_lang', 'ja')
        
        if not text:
            return jsonify({'error': '翻訳するテキストが入力されていません'}), 400
        
        # 自動検出の場合
        if source_lang == 'auto':
            source_lang = detect_language(text)
        
        # 翻訳実行
        translator = GoogleTranslator(source=source_lang, target=target_lang)
        translated_text = translator.translate(text)
        
        return jsonify({
            'success': True,
            'original_text': text,
            'translated_text': translated_text,
            'source_lang': source_lang,
            'target_lang': target_lang,
            'source_lang_name': LANGUAGE_MAP.get(source_lang, source_lang),
            'target_lang_name': LANGUAGE_MAP.get(target_lang, target_lang)
        })
    
    except Exception as e:
        logger.error(f"翻訳エラー: {e}")
        return jsonify({'error': f'翻訳中にエラーが発生しました: {str(e)}'}), 500

@app.route('/api/ocr', methods=['POST'])
def ocr():
    """画像OCR APIエンドポイント"""
    try:
        if 'image' not in request.files:
            return jsonify({'error': '画像ファイルがアップロードされていません'}), 400
        
        file = request.files['image']
        
        if file.filename == '':
            return jsonify({'error': 'ファイルが選択されていません'}), 400
        
        # ファイルサイズのチェック（1MB = 1048576 bytes）
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)  # ファイルポインタを先頭に戻す
        
        max_size = 1048576  # 1MB
        if file_size > max_size:
            return jsonify({'error': f'画像サイズが大きすぎます。1MB以下の画像を選択してください。（現在: {file_size / 1024 / 1024:.2f}MB）'}), 400
        
        # 画像形式のチェック
        allowed_extensions = ['.png', '.jpg', '.jpeg']
        file_ext = os.path.splitext(file.filename.lower())[1]
        if file_ext not in allowed_extensions:
            return jsonify({'error': '対応していない画像形式です。PNG、JPG、JPEG形式のみ対応しています。'}), 400
        
        # 画像を読み込み
        try:
            image = Image.open(io.BytesIO(file.read()))
        except Exception as e:
            logger.error(f"画像読み込みエラー: {e}")
            return jsonify({'error': '画像の読み込みに失敗しました。有効な画像ファイルを選択してください。'}), 400
        
        # 画像の前処理で精度向上
        # 画像をRGBに変換（RGBAやPモードの場合）
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # 画像サイズが大きすぎる場合はリサイズ（OCR精度向上のため）
        max_size = 2000
        if max(image.size) > max_size:
            ratio = max_size / max(image.size)
            new_size = (int(image.size[0] * ratio), int(image.size[1] * ratio))
            image = image.resize(new_size, Image.Resampling.LANCZOS)
        
        # 画像が小さすぎる場合は拡大（OCR精度向上のため）
        min_size = 100
        if min(image.size) < min_size:
            ratio = min_size / min(image.size)
            new_size = (int(image.size[0] * ratio), int(image.size[1] * ratio))
            image = image.resize(new_size, Image.Resampling.LANCZOS)
        
        # 画像の前処理をさらに改善
        # コントラスト調整
        try:
            enhancer = ImageEnhance.Contrast(image)
            image = enhancer.enhance(1.5)  # コントラストを1.5倍に
        except Exception as e:
            logger.warning(f"コントラスト調整エラー: {e}")
        
        # シャープネス調整
        try:
            enhancer = ImageEnhance.Sharpness(image)
            image = enhancer.enhance(1.2)  # シャープネスを1.2倍に
        except Exception as e:
            logger.warning(f"シャープネス調整エラー: {e}")
        
        logger.info(f"画像サイズ: {image.size}, モード: {image.mode}")
        
        # PIL Imageをnumpy配列に変換（EasyOCRはnumpy配列を要求）
        image_array = np.array(image)
        logger.info(f"numpy配列に変換完了: shape={image_array.shape}, dtype={image_array.dtype}")
        
        # EasyOCRでテキスト認識
        # 各言語用のリーダーで試行し、最も良い結果を選択
        all_results = []
        
        try:
            logger.info("日本語リーダーでテキスト認識を開始...")
            results_japanese = reader_japanese.readtext(image_array)
            logger.info(f"日本語リーダー結果: {len(results_japanese)}個のテキストを認識")
            if results_japanese:
                # 平均信頼度を計算
                avg_confidence = sum(conf for _, _, conf in results_japanese) / len(results_japanese)
                all_results.append(('ja', results_japanese, avg_confidence))
                logger.info(f"日本語リーダー: {len(results_japanese)}個のテキストを認識（平均信頼度: {avg_confidence:.2f}）")
                # 最初の3つの結果をログに出力
                for i, (bbox, text, conf) in enumerate(results_japanese[:3]):
                    logger.info(f"  テキスト{i+1}: '{text}' (信頼度: {conf:.3f})")
            else:
                logger.warning("日本語リーダー: テキストを認識できませんでした（空のリスト）")
        except Exception as e:
            logger.error(f"日本語リーダーエラー: {e}", exc_info=True)
        
        try:
            logger.info("韓国語リーダーでテキスト認識を開始...")
            results_korean = reader_korean.readtext(image_array)
            logger.info(f"韓国語リーダー結果: {len(results_korean)}個のテキストを認識")
            if results_korean:
                avg_confidence = sum(conf for _, _, conf in results_korean) / len(results_korean)
                all_results.append(('ko', results_korean, avg_confidence))
                logger.info(f"韓国語リーダー: {len(results_korean)}個のテキストを認識（平均信頼度: {avg_confidence:.2f}）")
                for i, (bbox, text, conf) in enumerate(results_korean[:3]):
                    logger.info(f"  テキスト{i+1}: '{text}' (信頼度: {conf:.3f})")
            else:
                logger.warning("韓国語リーダー: テキストを認識できませんでした（空のリスト）")
        except Exception as e:
            logger.error(f"韓国語リーダーエラー: {e}", exc_info=True)
        
        try:
            logger.info("英語リーダーでテキスト認識を開始...")
            results_english = reader_english.readtext(image_array)
            logger.info(f"英語リーダー結果: {len(results_english)}個のテキストを認識")
            if results_english:
                avg_confidence = sum(conf for _, _, conf in results_english) / len(results_english)
                all_results.append(('en', results_english, avg_confidence))
                logger.info(f"英語リーダー: {len(results_english)}個のテキストを認識（平均信頼度: {avg_confidence:.2f}）")
                for i, (bbox, text, conf) in enumerate(results_english[:3]):
                    logger.info(f"  テキスト{i+1}: '{text}' (信頼度: {conf:.3f})")
            else:
                logger.warning("英語リーダー: テキストを認識できませんでした（空のリスト）")
        except Exception as e:
            logger.error(f"英語リーダーエラー: {e}", exc_info=True)
        
        logger.info(f"all_resultsの数: {len(all_results)}")
        
        # 最も良い結果を選択（テキスト数と平均信頼度の両方を考慮）
        if not all_results:
            logger.error("どのリーダーもテキストを認識できませんでした。画像の詳細情報をログに出力します。")
            logger.error(f"画像情報 - サイズ: {image.size}, モード: {image.mode}")
            return jsonify({
                'success': False,
                'message': '画像からテキストを認識できませんでした。コンソールのログを確認してください。'
            }), 200
        
        # スコア計算: テキスト数 × 平均信頼度
        def calculate_score(result):
            lang, texts, avg_conf = result
            return len(texts) * avg_conf
        
        # スコアでソートして、最も良いものを選択
        all_results.sort(key=calculate_score, reverse=True)
        selected_lang, results, avg_conf = all_results[0]
        
        logger.info(f"選択された言語: {selected_lang}, 認識されたテキスト数: {len(results)}, 平均信頼度: {avg_conf:.2f}")
        
        # 認識されたテキストを結合
        # まずはすべてのテキストを取得して、後でフィルタリング
        detected_texts = []
        all_texts_with_conf = []
        
        logger.info(f"処理する結果数: {len(results)}")
        for idx, (bbox, text, confidence) in enumerate(results):
            all_texts_with_conf.append((text, confidence))
            logger.info(f"結果{idx+1}: テキスト='{text[:50]}...', 信頼度={confidence:.3f}")
        
        # 信頼度の閾値を段階的に下げてテキストを取得
        thresholds = [0.5, 0.3, 0.2, 0.1, 0.05]
        
        for threshold in thresholds:
            detected_texts = [text for text, conf in all_texts_with_conf if conf > threshold]
            if detected_texts:
                logger.info(f"信頼度閾値{threshold}で{len(detected_texts)}個のテキストを取得")
                break
        
        combined_text = ' '.join(detected_texts) if detected_texts else ''
        
        if not combined_text:
            logger.error(f"すべての信頼度レベルでテキストを認識できませんでした。認識された結果: {all_texts_with_conf}")
            # 最後の手段として、信頼度に関係なくすべてのテキストを使用
            detected_texts = [text for text, conf in all_texts_with_conf]
            combined_text = ' '.join(detected_texts)
            
            if not combined_text:
                logger.error("完全にテキストが認識されませんでした")
                return jsonify({
                    'success': False,
                    'message': '画像からテキストを認識できませんでした。コンソールのログを確認してください。'
                }), 200
            else:
                logger.warning(f"信頼度に関係なく{len(detected_texts)}個のテキストを使用します")
        
        # 認識されたテキストの言語を検出
        detected_lang = detect_language(combined_text)
        
        # 日本語に翻訳（既に日本語の場合はそのまま）
        translated_text = combined_text
        if detected_lang != 'ja':
            try:
                translator = GoogleTranslator(source=detected_lang, target='ja')
                translated_text = translator.translate(combined_text)
            except Exception as e:
                logger.warning(f"OCR後の翻訳エラー: {e}")
                translated_text = combined_text
        
        return jsonify({
            'success': True,
            'detected_text': combined_text,
            'translated_text': translated_text,
            'detected_lang': detected_lang,
            'detected_lang_name': LANGUAGE_MAP.get(detected_lang, detected_lang),
            'confidence_scores': [{'text': text, 'confidence': float(conf)} for _, text, conf in results if conf > 0.3]
        })
    
    except Exception as e:
        logger.error(f"OCRエラー: {e}")
        return jsonify({'error': f'画像認識中にエラーが発生しました: {str(e)}'}), 500

@app.route('/api/detect-language', methods=['POST'])
def detect_language_api():
    """言語検出APIエンドポイント"""
    try:
        data = request.get_json()
        text = data.get('text', '').strip()
        
        if not text:
            return jsonify({'error': 'テキストが入力されていません'}), 400
        
        detected_lang = detect_language(text)
        
        return jsonify({
            'success': True,
            'language': detected_lang,
            'language_name': LANGUAGE_MAP.get(detected_lang, detected_lang),
            'confidence': 0.8  # 簡易検出のため固定値
        })
    
    except Exception as e:
        logger.error(f"言語検出エラー: {e}")
        return jsonify({'error': f'言語検出中にエラーが発生しました: {str(e)}'}), 500

if __name__ == '__main__':
    # 開発サーバー起動
    app.run(debug=True, host='0.0.0.0', port=5001)
