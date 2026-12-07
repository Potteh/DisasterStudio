from PySide6.QtWidgets import QDialog,QFormLayout,QSpinBox,QCheckBox,QDialogButtonBox,QMessageBox
from source_filters import DEFAULTS

def edit(owner,s):
    d=QDialog(owner); d.setWindowTitle('Source filters'); form=QFormLayout(d); fields={}
    for k,v in DEFAULTS.items():
        if isinstance(v,bool): widget=QCheckBox(); widget.setChecked(s.get(k,v))
        else:
            widget=QSpinBox(); lo,hi=(-180,180) if k=='rotation' else (-100,100) if k=='brightness' else (0,200) if k in ('contrast','saturation') else (1,255) if k=='chroma_threshold' else (0,90) if k.startswith('crop') else (0,100); widget.setRange(lo,hi); widget.setValue(s.get(k,v))
        fields[k]=widget; form.addRow(k.replace('_',' ').title(),widget)
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel|QDialogButtonBox.Reset); form.addRow(buttons)
    def reset():
        for k,v in DEFAULTS.items():
            if isinstance(v,bool): fields[k].setChecked(v)
            else: fields[k].setValue(v)
    def accept():
        if fields['crop_left'].value()+fields['crop_right'].value()>=100 or fields['crop_top'].value()+fields['crop_bottom'].value()>=100: QMessageBox.warning(d,'Crop','Opposite crop values must total less than 100%.'); return
        d.accept()
    buttons.accepted.connect(accept); buttons.rejected.connect(d.reject); buttons.button(QDialogButtonBox.Reset).clicked.connect(reset)
    if d.exec()!=QDialog.Accepted:return None
    return {k:(w.isChecked() if isinstance(DEFAULTS[k],bool) else w.value()) for k,w in fields.items()}
