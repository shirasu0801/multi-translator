// タブ切り替え機能
document.querySelectorAll('.tab-button').forEach(button => {
    button.addEventListener('click', () => {
        const tabName = button.getAttribute('data-tab');
        
        // すべてのタブボタンとコンテンツを非アクティブに
        document.querySelectorAll('.tab-button').forEach(btn => btn.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(content => content.classList.remove('active'));
        
        // 選択されたタブをアクティブに
        button.classList.add('active');
        document.getElementById(`${tabName}-tab`).classList.add('active');
        
        // エラーメッセージを非表示
        hideError();
    });
});

// ローディング表示/非表示
function showLoading() {
    document.getElementById('loading').style.display = 'flex';
}

function hideLoading() {
    document.getElementById('loading').style.display = 'none';
}

// エラーメッセージ表示
function showError(message) {
    const errorDiv = document.getElementById('error-message');
    errorDiv.textContent = message;
    errorDiv.style.display = 'block';
    
    setTimeout(() => {
        hideError();
    }, 5000);
}

function hideError() {
    document.getElementById('error-message').style.display = 'none';
}

// テキスト翻訳機能
const translateBtn = document.getElementById('translate-btn');
const sourceText = document.getElementById('source-text');
const translatedText = document.getElementById('translated-text');
const sourceLang = document.getElementById('source-lang');
const targetLang = document.getElementById('target-lang');
const clearBtn = document.getElementById('clear-btn');
const copyBtn = document.getElementById('copy-btn');

translateBtn.addEventListener('click', async () => {
    const text = sourceText.value.trim();
    
    if (!text) {
        showError('翻訳するテキストを入力してください');
        return;
    }
    
    showLoading();
    
    try {
        const response = await fetch('/api/translate', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                text: text,
                source_lang: sourceLang.value,
                target_lang: targetLang.value
            })
        });
        
        const data = await response.json();
        hideLoading();
        
        if (data.success) {
            translatedText.textContent = data.translated_text;
            copyBtn.style.display = 'block';
        } else {
            showError(data.error || '翻訳に失敗しました');
        }
    } catch (error) {
        hideLoading();
        showError('ネットワークエラーが発生しました');
        console.error('Translation error:', error);
    }
});

clearBtn.addEventListener('click', () => {
    sourceText.value = '';
    translatedText.textContent = '';
    copyBtn.style.display = 'none';
});

copyBtn.addEventListener('click', () => {
    const text = translatedText.textContent;
    navigator.clipboard.writeText(text).then(() => {
        copyBtn.textContent = 'コピーしました！';
        setTimeout(() => {
            copyBtn.textContent = 'コピー';
        }, 2000);
    });
});

// Enterキーで翻訳（Shift+Enterで改行）
sourceText.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        translateBtn.click();
    }
});

// 画像アップロード機能
const uploadArea = document.getElementById('upload-area');
const imageInput = document.getElementById('image-input');
const imagePreview = document.getElementById('image-preview');
const previewImg = document.getElementById('preview-img');
const removeImageBtn = document.getElementById('remove-image-btn');
const ocrBtn = document.getElementById('ocr-btn');
const ocrResults = document.getElementById('ocr-results');
const detectedText = document.getElementById('detected-text');
const ocrTranslatedText = document.getElementById('ocr-translated-text');
const copyOcrBtn = document.getElementById('copy-ocr-btn');

// クリックでファイル選択
uploadArea.addEventListener('click', () => {
    imageInput.click();
});

// ドラッグ&ドロップ
uploadArea.addEventListener('dragover', (e) => {
    e.preventDefault();
    e.stopPropagation();
    uploadArea.style.background = '#e8f0ff';
});

uploadArea.addEventListener('dragleave', (e) => {
    e.preventDefault();
    e.stopPropagation();
    uploadArea.style.background = '#f8f9ff';
});

// ドキュメント全体のドロップを防止
document.addEventListener('dragover', (e) => {
    e.preventDefault();
});

document.addEventListener('drop', (e) => {
    e.preventDefault();
});

uploadArea.addEventListener('drop', (e) => {
    e.preventDefault();
    e.stopPropagation();
    uploadArea.style.background = '#f8f9ff';
    
    const files = e.dataTransfer.files;
    if (files && files.length > 0) {
        handleImageFile(files[0]);
    } else {
        showError('画像ファイルが選択されていません');
    }
});

// ファイル選択
imageInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        handleImageFile(e.target.files[0]);
    }
});

// 画像ファイル処理
let currentImageFile = null;  // 現在選択されている画像ファイルを保持

function handleImageFile(file) {
    // ファイルが存在しない場合
    if (!file) {
        showError('画像ファイルが選択されていません');
        return;
    }
    
    // 画像形式のチェック（png/jpg/jpegのみ）
    const allowedTypes = ['image/png', 'image/jpeg', 'image/jpg'];
    const fileExtension = file.name.toLowerCase().split('.').pop();
    const allowedExtensions = ['png', 'jpg', 'jpeg'];
    
    if (!allowedTypes.includes(file.type) && !allowedExtensions.includes(fileExtension)) {
        showError('対応していない画像形式です。PNG、JPG、JPEG形式のみ対応しています。');
        return;
    }
    
    // ファイルサイズのチェック（1MB = 1048576 bytes）
    const maxSize = 1048576; // 1MB
    if (file.size > maxSize) {
        showError('画像サイズが大きすぎます。1MB以下の画像を選択してください。');
        return;
    }
    
    // ファイルを保持
    currentImageFile = file;
    
    // FileListオブジェクトを作成してimageInputに設定
    try {
        const dataTransfer = new DataTransfer();
        dataTransfer.items.add(file);
        imageInput.files = dataTransfer.files;
    } catch (e) {
        // DataTransferがサポートされていない場合のフォールバック
        console.warn('DataTransfer not supported, using file reference only');
    }
    
    const reader = new FileReader();
    reader.onerror = () => {
        showError('画像の読み込みに失敗しました');
    };
    reader.onload = (e) => {
        previewImg.src = e.target.result;
        uploadArea.style.display = 'none';
        imagePreview.style.display = 'block';
        ocrBtn.style.display = 'block';
        ocrResults.style.display = 'none';
    };
    reader.readAsDataURL(file);
}

// 画像削除
removeImageBtn.addEventListener('click', () => {
    imageInput.value = '';
    currentImageFile = null;  // ファイル参照もクリア
    uploadArea.style.display = 'block';
    imagePreview.style.display = 'none';
    ocrBtn.style.display = 'none';
    ocrResults.style.display = 'none';
});

// OCR実行
ocrBtn.addEventListener('click', async () => {
    // ドラッグアンドドロップまたはファイル選択のどちらからでも取得
    const file = currentImageFile || imageInput.files[0];
    
    if (!file) {
        showError('画像が選択されていません');
        return;
    }
    
    showLoading();
    
    const formData = new FormData();
    formData.append('image', file);
    
    try {
        const response = await fetch('/api/ocr', {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        hideLoading();
        
        if (data.success) {
            detectedText.textContent = data.detected_text;
            ocrTranslatedText.textContent = data.translated_text;
            ocrResults.style.display = 'block';
        } else {
            showError(data.message || data.error || '文字認識に失敗しました');
        }
    } catch (error) {
        hideLoading();
        showError('ネットワークエラーが発生しました');
        console.error('OCR error:', error);
    }
});

// OCR結果をコピー
copyOcrBtn.addEventListener('click', () => {
    const text = ocrTranslatedText.textContent;
    navigator.clipboard.writeText(text).then(() => {
        copyOcrBtn.textContent = 'コピーしました！';
        setTimeout(() => {
            copyOcrBtn.textContent = '結果をコピー';
        }, 2000);
    });
});
