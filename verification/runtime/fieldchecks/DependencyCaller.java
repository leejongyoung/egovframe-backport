import org.apache.commons.validator.Arg;
import org.apache.commons.validator.Field;
import org.apache.commons.validator.Validator;
import org.apache.commons.validator.ValidatorAction;
import org.apache.commons.validator.ValidatorResources;
import org.springframework.context.MessageSourceResolvable;
import org.springframework.validation.BeanPropertyBindingResult;
import org.springframework.validation.FieldError;
import org.springmodules.validation.commons.FieldChecks;

public final class DependencyCaller {
    public static void main(String[] args) {
        // 이전 클래스 경로에서도 Spring 바인딩보다 먼저 실제 Commons Field를 생성한다.
        Field field = new Field();
        field.setProperty("value");
        field.setKey("value");
        field.addVar("test", "(*this* == 'Backport')", null);
        Arg arg = new Arg();
        arg.setKey("probe.value");
        arg.setPosition(0);
        arg.setResource(true);
        field.addArg(arg);
        new Form("Backport").check(field, true);
        new Form("Other").check(field, false);
        System.out.println("validWhen=true,false;value:probe.invalid:probe.value");
    }

    public static final class Form {
        private final String value;

        Form(String value) {
            this.value = value;
        }

        public String getValue() {
            return value;
        }

        void check(Field field, boolean expected) {
            Validator validator = new Validator(new ValidatorResources(), "probe");
            validator.setParameter(Validator.BEAN_PARAM, this);
            ValidatorAction action = new ValidatorAction();
            action.setName("validwhen");
            action.setMsg("probe.invalid");
            BeanPropertyBindingResult errors = new BeanPropertyBindingResult(this, "probe");
            boolean valid = FieldChecks.validateValidWhen(this, action, field, errors, validator);
            if (valid != expected || errors.getErrorCount() != (expected ? 0 : 1)) {
                throw new AssertionError(errors);
            }
            if (!valid) {
                FieldError error = errors.getFieldError("value");
                if (error == null || !value.equals(error.getRejectedValue()) || !"probe.invalid".equals(error.getCode())
                        || error.getArguments() == null || error.getArguments().length != 1
                        || !(error.getArguments()[0] instanceof MessageSourceResolvable)
                        || !"probe.value".equals(((MessageSourceResolvable) error.getArguments()[0]).getDefaultMessage())) {
                    throw new AssertionError(errors);
                }
            }
        }
    }
}
